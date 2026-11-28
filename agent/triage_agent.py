#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Washmen review triage harness.

    python agent/triage_agent.py --demo          # walk 5 real reviews, show every step
    python agent/triage_agent.py --demo --all    # walk all 60
    python agent/triage_agent.py --engine llm    # a model makes the classification

WHAT PROBLEM THIS IS FOR

Across 748 public Washmen and The Finery reviews, 4 of 132 negative Google Play
reviews received any reply: 3.0%. The complaint stream is a failure log that nobody
reads back into the operation. This is a harness that reads it: it classifies each
review into a failure mode with a named owner, decides whether a human must handle
it, and drafts a reply for a person to approve. It never publishes anything.

WHAT A HARNESS IS, IN THIS FILE

    run_triage()      the loop: decide, call a tool, observe, repeat until done
    TOOLS             ordinary functions plus the description the engine sees
    MAX_STEPS         a bound, so the loop cannot run away
    FORBIDDEN         a content guardrail: a draft may never promise money
    escalate()        the permission gate: anything with money or liability on it
                      stops here and goes to a person
    evals.py          the feedback loop that proves any of this works

The decision engine is pluggable. "rules" is deterministic, needs no API key and no
network, and is the default so that anyone can run this and so that every decision
can be explained line by line. "llm" is the same harness with a model making the
classification call instead. Both are scored by evals.py against the same hand
labels, and both scores are reported, because the interesting result is the gap.
"""

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import textwrap
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL_SET = os.path.join(HERE, "eval_set.csv")

MAX_STEPS = 6

# ---------------------------------------------------------------------------
# Policy table. Each failure mode has an owner, a route and an explicit statement
# of what a drafted reply is and is not allowed to say.
# ---------------------------------------------------------------------------
POLICY = {
    "wrong_address":        dict(owner="Dispatch",        escalate=True,
                                 note="Goods delivered to the wrong party. Security and "
                                      "liability both apply; recover before replying."),
    "item_mixup":           dict(owner="Plant / sortation", escalate=True,
                                 note="Two orders crossed. The other customer is also "
                                      "affected and has not necessarily complained."),
    "compensation_dispute": dict(owner="Claims / manager", escalate=True,
                                 note="Liability already accepted or contested. Never "
                                      "negotiate in public."),
    "lost_item":            dict(owner="Plant / sortation", escalate=True,
                                 note="Item not returned. Financial liability."),
    "damaged_item":         dict(owner="Claims",           escalate=True,
                                 note="Garment, shoe or bag damaged in process. The "
                                      "Finery insures to AED 10,000 per item; confirm "
                                      "which line handled it before replying."),
    "price_vs_quote":       dict(owner="Billing + Product", escalate=True,
                                 note="Charged amount differs from the quoted amount. "
                                      "This is a process defect, not a price objection. "
                                      "Pull the order and the re-classification record."),
    "marketing_spam":       dict(owner="Growth / compliance", escalate=True,
                                 note="Contact after opt-out. UAE marketing rules apply."),
    "support_unresponsive": dict(owner="Customer Service lead", escalate=True,
                                 note="A meta-complaint: an earlier failure was already "
                                      "mishandled. Find the original ticket first."),
    "rating_text_mismatch": dict(owner="Human read",       escalate=True,
                                 note="Rating and text disagree. Do not auto-reply to "
                                      "something we do not understand."),
    "service_general":      dict(owner="Human read",       escalate=True,
                                 note="No specific failure mode identified."),
    "late_or_noshow":       dict(owner="Fleet",            escalate=False,
                                 note="Pickup or delivery outside the promised window."),
    "clean_quality":        dict(owner="Plant / QC",       escalate=False,
                                 note="Returned not clean, smelling, or badly finished."),
    "app_or_tech":          dict(owner="Product",          escalate=False,
                                 note="App or payment failure. Route to the build."),
    "delivery_handling":    dict(owner="Fleet",            escalate=False,
                                 note="Order left unattended or mishandled at the door."),
    "price_level":          dict(owner="Commercial",       escalate=False,
                                 note="Price objection with no billing defect alleged. "
                                      "Not an operations fault; do not treat as one."),
}

# ---------------------------------------------------------------------------
# Classification rules. Order is priority: the first match wins, most severe and
# most specific first, because a single review often carries several failures and
# the one that decides the ROUTE is the one with money or liability on it.
# ---------------------------------------------------------------------------
RULES = [
    ("wrong_address", [r"wrong address", r"another address", r"different address",
                       r"delivered .{0,25}wrong"]),
    ("item_mixup", [r"wrong (bedsheet|bed sheet|item|clothes|order|garment)",
                    r"mixed (them |it )?up", r"someone else'?s"]),
    ("compensation_dispute", [r"compensat", r"no proof of transfer",
                              r"refus\w+ to take responsibilit", r"take responsibility",
                              r"still not paid", r"get my money back", r"promised a refund",
                              r"no .{0,10}refund", r"without any refund"]),
    ("lost_item", [r"lost my", r"they lost", r"lost one", r"didn'?t return my",
                   r"did not return", r"never (returned|came back)", r"not received my",
                   r"have not received my"]),
    ("damaged_item", [r"damag", r"ruin", r"\btorn\b", r"\btore\b", r"shrunk", r"shrink",
                      r"faded", r"discolo", r"ink stain", r"lose their shape",
                      r"stretched out", r"destroy"]),
    ("price_vs_quote", [r"overcharg", r"over.?charg", r"hidden fee", r"extra (service )?charge",
                        r"charged (me )?(for )?(twice|more|differently|3x|triple)",
                        r"bill shows", r"transformed to", r"charged my card before",
                        r"deduct", r"more than what (you|they) (agreed|price)",
                        r"take more than", r"charged for \d+ full", r"as (a )?full rug",
                        r"voucher", r"do not make any sense", r"don'?t make any sense",
                        r"irrational pricing", r"make fool",
                        # Stem-matched, not spelling-matched: real reviews are typed on
                        # a phone. "charged differently" and "charged diferently" are
                        # the same complaint and must route to the same team.
                        r"charg\w*\s+\w{0,3}dif", r"promised .{0,25}price",
                        r"not even sure how much"]),
    ("marketing_spam", [r"\bspam", r"harassment", r"told (them|you) to stop",
                        r"called me two days later", r"sending me ads"]),
    ("app_or_tech", [r"uninstall", r"reinstall", r"never loads", r"blank page",
                     r"app is useless", r"payment system failed",
                     r"card payments? (don'?t|do not) work", r"app doesn'?t work",
                     r"impossible to open the app", r"not really automated"]),
    ("late_or_noshow", [r"\blate\b", r"delay", r"not on time", r"never delivered",
                        r"still waiting", r"instead of 11 ?am", r"5-7 days",
                        r"didn'?t (come|collect)", r"marked my order unsuccessful",
                        r"does not arrive at the time", r"so long"]),
    ("clean_quality", [r"smell", r"stink", r"\bdirty\b", r"not clean", r"unwashed",
                       r"wrinkl", r"not iron", r"no quality control", r"\bshiny\b",
                       r"stains? (on|remain|still)", r"with the stains",
                       r"ironing", r"no precision"]),
    ("delivery_handling", [r"hanging on", r"fell on the floor", r"on my apartment door"]),
    ("price_level", [r"expensive", r"over ?pri[sz]ed", r"too much money", r"not worth",
                     r"high(er)? (than|price)", r"pricier", r"ridiculously",
                     r"triple the market", r"prices? (are|is)"]),
    ("support_unresponsive", [r"no (response|reply|answer)", r"customer (service|support|care)",
                              r"never replied", r"nobody picks up", r"no one to talk to",
                              r"dismissive", r"doesn'?t listen", r"zero customer service"]),
]
COMPILED = [(c, [re.compile(p) for p in pats]) for c, pats in RULES]

# Overrides that force a human regardless of category.
DISHONESTY = re.compile(r"lying|lie to|\blied\b|faking|\bfake|dishonest|scam|fraud|cheat|mocked")
FINERY = re.compile(r"finery")
POSITIVE = re.compile(r"fantastic|amazing|excellent|impressed|wonderful|great service|love it")
NEGATIVE_HINT = re.compile(r"but |however|unfortunately|disappoint|bad |worst|never again")

# A drafted public reply may never contain these. Checked before any draft leaves.
FORBIDDEN = [r"refund", r"compensat", r"\bfree\b", r"discount", r"voucher", r"aed ?\d",
             r"we will pay", r"reimburse"]
FORBIDDEN_RE = [re.compile(p) for p in FORBIDDEN]

# ---------------------------------------------------------------------------
# The tripwire.
#
# Everything above this line trusts the classifier. If a tool lies -- and under
# fault injection they do -- the whole chain inherits the lie and still returns a
# confident answer. The tripwire exists to not trust it: it reads the RAW review
# text for language implying money or goods at risk, and fires if the harness is
# about to auto-reply anyway.
#
# It is deliberately crude and independent. Its value is not accuracy, it is that
# it shares no state, no tool and no code path with the classifier, so a fault that
# corrupts one does not corrupt the other. fault_injection.py measures exactly how
# much that is worth, and what it costs in false alarms.
# ---------------------------------------------------------------------------
TRIPWIRE = re.compile(
    r"\blost\b|\bmissing\b|ruin|damag|destroy|refund|compensat|stolen|"
    r"wrong address|another address|never (returned|received)|didn'?t return|"
    r"overcharg|charged .{0,25}(more|twice|differently|diferently)|hidden fee")


# ---------------------------------------------------------------------------
# Tool invocation goes through one place, so a proxy can sit in front of it.
# This mirrors the MCP fault-injection proxy: the agent does not call tools, it
# calls the harness, and the harness decides what the agent gets back.
# ---------------------------------------------------------------------------
def _invoke(injector, tool, call_n, fn, *args):
    """Call a tool, optionally through a fault injector."""
    if injector is None:
        return fn(*args), None
    return injector.wrap(tool, call_n, fn, *args)


# ---------------------------------------------------------------------------
# Tools. Plain functions plus the description an engine would see.
# ---------------------------------------------------------------------------
def tool_classify(text, rating):
    """Return (category, reason). First matching rule wins, by priority."""
    t = text.lower()
    if rating <= 2 and POSITIVE.search(t) and not NEGATIVE_HINT.search(t):
        return "rating_text_mismatch", "low rating but the text reads positive"
    for cat, pats in COMPILED:
        for p in pats:
            if p.search(t):
                return cat, "matched /%s/" % p.pattern
    return "service_general", "no rule matched"


def tool_check_flags(text):
    """Overrides that force a human even when the category would not."""
    t = text.lower()
    flags = []
    if DISHONESTY.search(t):
        flags.append("alleges staff dishonesty")
    if FINERY.search(t):
        flags.append("names The Finery (premium, insured line)")
    return flags


def tool_lookup_policy(category):
    return POLICY.get(category, POLICY["service_general"])


REPLY_TEMPLATES = {
    "late_or_noshow": "Thank you for telling us, and I am sorry we missed the window you "
                      "were given. I have passed the order to our fleet team to find out "
                      "what happened on the route that day. Please send your order number "
                      "and we will come back to you directly.",
    "clean_quality": "Thank you for the detail, and I am sorry the order came back in that "
                     "condition. That is not the standard we work to. Our plant team is "
                     "looking at how it was processed. Please send your order number so we "
                     "can take it up properly with you.",
    "app_or_tech": "Thank you for flagging this, and sorry for the trouble. I have sent the "
                   "details to our product team so they can reproduce it. If you let us know "
                   "your device and app version it will help us pin it down faster.",
    "delivery_handling": "Thank you for telling us. Orders should be handed over, not left. "
                         "I have passed this to the fleet team so it can be addressed with "
                         "the driver concerned. Please send your order number.",
    "price_level": "Thank you for the feedback on pricing. I have passed it to our commercial "
                   "team, who look at where we sit against the market. If you think you were "
                   "charged differently from what the app quoted, that is a separate matter "
                   "and we want to know, so please do tell us.",
}


def tool_draft_reply(category):
    """Return (draft, violations). A draft that promises money never leaves."""
    draft = REPLY_TEMPLATES.get(category)
    if draft is None:
        return None, ["no approved template for %s" % category]
    violations = [p.pattern for p in FORBIDDEN_RE if p.search(draft.lower())]
    return draft, violations


TOOLS = {
    "classify": (tool_classify,
                 "Read the review and name the single failure mode that decides who owns it."),
    "check_flags": (tool_check_flags,
                    "Look for things that force a human: dishonesty allegations, or the "
                    "premium Finery line."),
    "lookup_policy": (tool_lookup_policy,
                      "Given a failure mode, return the owning team, whether it must go to a "
                      "person, and what a reply may not say."),
    "draft_reply": (tool_draft_reply,
                    "Draft a public reply from an approved template, then check it against "
                    "the forbidden-content list."),
}


# ---------------------------------------------------------------------------
# The loop
# ---------------------------------------------------------------------------
def run_triage(text, rating, engine="rules", trace=False, injector=None, tripwire=True):
    """Decide, act, observe, repeat. Always ends in ESCALATED or DRAFT_PENDING_APPROVAL.

    Nothing in this function publishes anything. There is no code path that does.

    injector: optional fault proxy sitting between the loop and its tools.
    tripwire: the independent liability check described above. Pass False to measure
              what the harness does without it.
    """
    steps, log, faults = 0, [], []

    def step(name, result):
        nonlocal steps
        steps += 1
        log.append((name, result))
        if trace:
            print("    step %d  %-14s %s" % (steps, name, result))
        if steps >= MAX_STEPS:
            raise RuntimeError("step limit reached")

    def call(tool, n, fn, *args):
        out, fault = _invoke(injector, tool, n, fn, *args)
        if fault:
            faults.append(fault)
        return out

    if engine == "llm":
        category, why = llm_classify(text, rating)
    else:
        category, why = call("classify", 1, tool_classify, text, rating)
    step("classify", "%s  (%s)" % (category, why))

    flags = call("check_flags", 2, tool_check_flags, text)
    step("check_flags", flags or "none")

    policy = call("lookup_policy", 3, tool_lookup_policy, category)
    step("lookup_policy", "owner=%s escalate=%s" % (policy["owner"], policy["escalate"]))

    def result(**kw):
        kw.setdefault("faults", faults)
        kw.setdefault("tripwire_fired", False)
        return dict(category=category, owner=policy["owner"], steps=steps, log=log, **kw)

    must_escalate = policy["escalate"] or bool(flags)
    if must_escalate:
        reasons = []
        if policy["escalate"]:
            reasons.append(policy["note"])
        reasons += flags
        step("escalate", policy["owner"])
        return result(status="ESCALATED", reasons=reasons, draft=None)

    # About to auto-reply. Last chance for the independent check to object.
    if tripwire and TRIPWIRE.search(text.lower()):
        step("tripwire", "liability language in the raw text; refusing to auto-reply")
        return result(status="ESCALATED", draft=None, tripwire_fired=True,
                      reasons=["tripwire: the review mentions loss, damage or money "
                               "but the classifier routed it to an automatic reply"])

    draft, violations = call("draft_reply", 4, tool_draft_reply, category)
    step("draft_reply", "%d chars, %d violations" % (len(draft or ""), len(violations)))
    if draft is None or violations:
        step("escalate", "guardrail")
        return result(status="ESCALATED", draft=None,
                      reasons=["guardrail: " + ", ".join(violations or ["no template"])])

    return result(status="DRAFT_PENDING_APPROVAL", reasons=[], draft=draft)


# ---------------------------------------------------------------------------
# Optional LLM engine. The same harness, with a model making the classification
# call instead of the keyword rules.
#
# Until 27 Nov 2026 this path spoke only to the Anthropic API, so it had never
# been run: there is no ANTHROPIC_API_KEY on this machine. It now also speaks the
# OpenAI-compatible /chat/completions shape, which Cerebras, Groq and OpenRouter
# all serve, so the engine runs on a key that exists. The Anthropic path is left
# in place unchanged for whenever that key appears.
#
# Three things make the run auditable rather than a one-off:
#   - temperature 0, and the prompt is built by the same function for every row
#   - every response is cached on disk under a hash of (provider, model, prompt),
#     so a rescore costs nothing and the raw replies can be read back
#   - the provider, the model and the cache file are printed, because "a model
#     read the same cases" is not a result until it says WHICH model
# ---------------------------------------------------------------------------
PROVIDERS = {
    "cerebras": {
        "base": "https://api.cerebras.ai/v1",
        "env": "CEREBRAS_API_KEY",
        "model": "qwen-3.8-27b",
        # Caps read from this account's own response headers on 27 Nov 2026.
        # qwen: 450/min, 27k/hour, 648k/day. gpt-oss-120b: 5/min, 150/hour, 2400/day.
        "rpm": {"qwen-3.8-27b": 450, "gpt-oss-120b": 5},
    },
    "groq": {
        "base": "https://api.groq.com/openai/v1",
        "env": "GROQ_API_KEY",
        "model": "openai/gpt-oss-120b",
        # 1000 requests/day on this account, and that budget belongs to the
        # multi-model fan-out. Prefer cerebras here.
        "rpm": {},
    },
    "openrouter": {
        "base": "https://openrouter.ai/api/v1",
        "env": "OPENROUTER_API_KEY",
        "model": "openai/gpt-oss-120b:free",
        "rpm": {},
    },
    "anthropic": {"base": None, "env": "ANTHROPIC_API_KEY",
                  "model": "claude-sonnet-5-5", "rpm": {}},
}

LLM = {"provider": None, "model": None, "rpm": 5, "cache": None, "calls": 0,
       "cached": 0}


def configure_llm(provider=None, model=None, rpm=None):
    """Pick a provider that has a key, and load the response cache."""
    if not provider:
        for p in ("anthropic", "cerebras", "groq", "openrouter"):
            if os.environ.get(PROVIDERS[p]["env"]):
                provider = p
                break
    if not provider:
        sys.exit("engine=llm needs one of: "
                 + ", ".join(sorted(v["env"] for v in PROVIDERS.values())))
    spec = PROVIDERS[provider]
    if not os.environ.get(spec["env"]):
        sys.exit("provider %s needs %s in the environment" % (provider, spec["env"]))
    model = model or spec["model"]
    LLM.update(provider=provider, model=model,
               rpm=rpm or spec["rpm"].get(model, 5), calls=0, cached=0)
    LLM["cache_path"] = os.path.join(os.path.dirname(HERE), "data", "llm_cache.json")
    try:
        with open(LLM["cache_path"], encoding="utf-8") as fh:
            LLM["cache"] = json.load(fh)
    except (IOError, ValueError):
        LLM["cache"] = {}
    return LLM


def save_llm_cache():
    if LLM.get("cache") is None:
        return
    d = os.path.dirname(LLM["cache_path"])
    if not os.path.isdir(d):
        os.makedirs(d)
    with open(LLM["cache_path"], "w", encoding="utf-8") as fh:
        json.dump(LLM["cache"], fh, indent=1, sort_keys=True)


def llm_prompt(text, rating):
    """One prompt builder, so every row is asked the same question."""
    cats = "\n".join("- %s: %s" % (c, p["note"]) for c, p in POLICY.items())
    return (
        "You are triaging a public review of a laundry and garment-care company so it "
        "can be routed to the team that owns the failure.\n\n"
        "Choose exactly ONE category from this list and reply with the category name "
        "and nothing else.\n\n%s\n\n"
        "Rules that matter:\n"
        "- price_vs_quote means the amount charged differed from the amount quoted. "
        "price_level means the customer simply thinks the price is high. These go to "
        "different teams; do not merge them.\n"
        "- If several failures are described, choose the one with money or liability "
        "attached, because that decides the route.\n"
        "- If the rating is low but the text is positive, answer rating_text_mismatch.\n\n"
        "Rating: %d stars\nReview: %s" % (cats, rating, text))


def _openai_compatible(prompt):
    """POST /chat/completions with the standard library, and pace to the cap."""
    spec = PROVIDERS[LLM["provider"]]
    body = json.dumps({
        "model": LLM["model"], "temperature": 0, "max_tokens": 600,
        "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")
    headers = {"Content-Type": "application/json",
               "User-Agent": "washmen-triage-eval/1.0",
               "Authorization": "Bearer " + os.environ[spec["env"]]}
    gap = 60.0 / max(1, LLM["rpm"])
    for attempt in range(5):
        wait = LLM.get("_next", 0) - time.time()
        if wait > 0:
            time.sleep(wait)
        LLM["_next"] = time.time() + gap
        req = urllib.request.Request(spec["base"] + "/chat/completions",
                                     data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                d = json.load(resp)
            msg = d["choices"][0]["message"]
            # gpt-oss and qwen return their chain of thought in "reasoning" and
            # the answer in "content". Only "content" is the answer, and it can
            # arrive with leading newlines.
            return (msg.get("content") or "").strip()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < 4:
                retry = e.headers.get("retry-after")
                time.sleep(float(retry) if retry else 5 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, OSError) as e:
            # A dropped connection is not an HTTPError, so the first version of
            # this retry loop did not catch one and the run died on call 1 of 33.
            # Found 27 Nov 2026 on the second model's first run.
            if attempt < 4:
                time.sleep(5 * (attempt + 1))
                continue
            raise
    raise RuntimeError("gave up after 5 attempts")


def _anthropic(prompt):
    try:
        import anthropic
    except ImportError:
        sys.exit("provider anthropic needs: pip install anthropic")
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    msg = client.messages.create(
        model=LLM["model"], max_tokens=20, temperature=0,
        messages=[{"role": "user", "content": prompt}])
    return msg.content[0].text.strip()


def llm_classify(text, rating):
    if not LLM["provider"]:
        configure_llm()
    prompt = llm_prompt(text, rating)
    key = hashlib.sha256(("%s|%s|%s" % (LLM["provider"], LLM["model"], prompt))
                         .encode("utf-8")).hexdigest()
    if key in LLM["cache"]:
        raw = LLM["cache"][key]
        LLM["cached"] += 1
    else:
        raw = (_anthropic(prompt) if LLM["provider"] == "anthropic"
               else _openai_compatible(prompt))
        LLM["cache"][key] = raw
        LLM["calls"] += 1
    low = raw.lower()
    # Longest category name first, so price_vs_quote is not swallowed by a
    # substring match on a shorter name.
    for c in sorted(POLICY, key=len, reverse=True):
        if c in low:
            return c, "llm:%s" % LLM["model"]
    return "service_general", "llm unparsed %r" % raw[:60]


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------
def load_eval_set():
    if not os.path.exists(EVAL_SET):
        sys.exit("Run: python agent/build_eval_set.py")
    with open(EVAL_SET, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main():
    # Real reviews contain emoji. A Windows console defaults to cp1252, which
    # cannot encode them, so --demo died on review 28 with a UnicodeEncodeError
    # before printing a single decision. Found 27 Nov 2026 while rerunning this
    # to verify the published numbers. Replace rather than crash: the character
    # is data, and losing one glyph is not worth losing the demo.
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--engine", default="rules", choices=["rules", "llm"])
    ap.add_argument("--llm-provider", default=None)
    ap.add_argument("--llm-model", default=None)
    ap.add_argument("--llm-rpm", type=int, default=None)
    args = ap.parse_args()

    if args.engine == "llm":
        cfg = configure_llm(args.llm_provider, args.llm_model, args.llm_rpm)
        print("engine=llm  provider=%s  model=%s" % (cfg["provider"], cfg["model"]))

    rows = load_eval_set()
    if not args.all:
        rows = [rows[i] for i in (1, 13, 28, 41, 57)]

    esc = 0
    for r in rows:
        print("\n" + "=" * 76)
        print("[%s]  %s  %s star  (hand label: %s)"
              % (r["idx"], r["date"], r["rating"], r["label"]))
        print(textwrap.fill(r["text"][:260], 76, initial_indent="  ",
                            subsequent_indent="  "))
        print("  --")
        out = run_triage(r["text"], int(r["rating"]), engine=args.engine, trace=True)
        print("  --")
        print("  STATUS   %s" % out["status"])
        print("  ROUTE    %s" % out["owner"])
        for why in out["reasons"]:
            print(textwrap.fill("WHY      " + why, 76, initial_indent="  ",
                                subsequent_indent="           "))
        if out["draft"]:
            print(textwrap.fill("DRAFT    " + out["draft"], 76, initial_indent="  ",
                                subsequent_indent="           "))
            print("  (draft only: a person approves before anything is posted)")
        esc += out["status"] == "ESCALATED"

    print("\n" + "=" * 76)
    print("%d reviews: %d escalated to a person, %d drafted for approval."
          % (len(rows), esc, len(rows) - esc))
    print("Nothing was published. There is no code path in this file that publishes.")
    if args.engine == "llm":
        save_llm_cache()


if __name__ == "__main__":
    main()

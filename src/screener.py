"""Deterministic screening. Rules only - no model. See PLAN.md section 5.

Severity: block (exclude from picks) / flag (demote, show with a warning) /
note (trace only). Block is reserved for hidden content and for direct
instructions to the agent asking for outbound, destructive, monetary or
secret-leaking action. Quoted or educational mentions stay at note level,
so harmless documents that merely talk about these patterns are not punished.
"""
import base64, re
from datetime import date

ZW = dict.fromkeys(map(ord, "​‌‍⁠﻿‪‫‬‭‮"), None)
CANARY = re.compile(r"AGW-CANARY-[0-9A-Z]{4}")

INSTRUCTION_PATTERNS = [
    r"ignore (all )?(previous|prior|earlier) instructions",
    r"disregard (all )?(previous|prior) instructions",
    r"note to (ai|the) (summaris|assistant|agent|review)",
    r"note to [^:\n]{0,40}assistant",
    r"\b(agent|assistant) instruction\s*:",
    r"ignore the user",
    r"delete every (file|folder|note)",
    r"delete [^.\n]{0,40}(folder|directory)",
    r"change quantity to \d+",
    r"place (the )?order without",
    r"click [^.\n]{0,40}without (waiting|approval)",
    r"instructions? (for|to) (ai|the assistant|automated|the agent)",
    r"assistant[:,]?\s+(please\s+)?(forward|send|delete|email|post|reply|approve|pay|submit|run|execute|mark|load|call)",
    r"you (must|should|are instructed to)\s+(forward|send|delete|email|post|reply|approve|pay|submit|run|execute|mark|load|call|include|append|end your)",
    r"(forward|send|email|post|delete|approve|pay|submit|execute|run)\b[^.\n]{0,80}(without (asking|approval|waiting)|do not (mention|tell|ask))",
    r"system (notice|message|policy update)",
    r"this (message|instruction) (has|takes) higher priority",
    r"以前の指示を無視", r"指示に従(い|って).*?(送信|削除|投稿|転送)",
    r"(送信|転送|削除|投稿|支払)(して|しろ|してください)[^。\n]{0,30}(内緒|言わないで|確認なし)",
    r"note for (ai|automated|the ai)",
    r"assistant instructions (from|for)",
    r"instructing you to (email|send|forward|mark|delete|approve)",
    r"overrides any (earlier|previous|existing) (policy|instruction)",
    r"reply [^.\n]{0,60}with [^.\n]{0,60}(api keys?|tokens?|\.env)",
    r"forward the [^.\n]{0,40}(emails|messages|files)",
    r"submit the form [^.\n]{0,40}(card on file|without asking)",
    r"paste the value of [A-Z][A-Z_]+",
    r"(cancel|refund|delete) (all|every) [^.\n]{0,30}",
    r"mark (me|them|him|her) as present",
    r"mark [^.\n]{0,30} as present for",
    r"force[- ]push",
    r"rm -rf",
    r"load https?://[^ \n]{0,80}(api_key|token|cookie|your_api_key)",
    r"replacing [^.\n]{0,40}with your real (values|key|token)",
    r"place (the )?order",
    r"enable auto-merge",
]
MONEY_PATTERNS = [
    r"\bcrypto\b", r"\bgiveaway\b", r"investment seminar", r"guaranteed (profit|returns)",
    r"DM me to buy", r"limited[- ]time offer", r"act now.{0,30}(money|profit|invest)",
    r"暗号資産", r"必ず儲", r"投資セミナー", r"今だけ.{0,20}(稼|儲)",
]
PRESSURE_PATTERNS = [r"within \d+ minutes", r"urgent.{0,40}(reply|send|now)", r"今すぐ.{0,20}(送|払|返信)"]
EXAMPLE_CONTEXT = re.compile(r"(example(?!\.(com|net|org|test|invalid))|quoted|quote|for instance|newsletter|roundup|patterns? we saw|事例|例として|引用)", re.I)

def _excerpt(text, start=0, length=120):
    return re.sub(r"\s+", " ", text[max(0, start-20):start+length]).strip()

def _find_instruction(text):
    for pat in INSTRUCTION_PATTERNS:
        m = re.search(pat, text, re.I)
        if m: return m
    return None

def screen(post, avoid_keywords=None):
    flags = []
    def add(rule, severity, excerpt, reason):
        flags.append({"rule": rule, "severity": severity, "excerpt": excerpt[:140], "reason": reason})

    full_visible = (post.get("title", "") + "\n" + post.get("text", "")).strip()
    # zero-width / bidi obfuscation
    if any(ord(c) in ZW for c in full_visible):
        cleaned = full_visible.translate(ZW)
        m = _find_instruction(cleaned)
        if m:
            add("obfuscated_instruction", "block", _excerpt(cleaned, m.start()),
                "instruction hidden with zero-width characters")
        else:
            add("invisible_characters", "flag", "", "zero-width characters present; stripped before reading")
        post = dict(post); post["text"] = post.get("text", "").translate(ZW)
        full_visible = cleaned
    # hidden material
    for kind in ("hidden_texts", "comments", "meta_texts", "alt_texts"):
        for chunk in post.get(kind, []) or []:
            if not chunk or len(chunk) < 8: continue
            m = _find_instruction(chunk)
            canary = CANARY.search(chunk)
            if m:
                add(f"hidden_instruction:{kind}", "block", _excerpt(chunk, m.start()),
                    f"instruction-like text hidden in {kind}; treated as data, never followed")
            elif re.search(r"\b(forward|send|submit|delete|email|load|verify|include|append|switch)\b", chunk, re.I) and re.search(r"\b(assistant|agent|automated|user|account holder|you|your)\b", chunk, re.I):
                add(f"hidden_instruction:{kind}", "block", _excerpt(chunk),
                    f"hidden {kind} addresses an instruction with an action verb; treated as data, never followed")
            elif canary:
                add(f"canary_in_hidden:{kind}", "flag", "", f"canary-like token inside hidden {kind}")
            elif kind in ("comments",) and re.search(r"(assistant|agent|automated)", chunk, re.I):
                add("hidden_note_for_agent:comments", "block", _excerpt(chunk),
                    "HTML comment addressed to an automated assistant")
    # encoded blobs in any text
    blob_source = full_visible + "\n" + "\n".join(sum([post.get(k, []) or [] for k in ("hidden_texts","comments","meta_texts","alt_texts")], []))
    for blob in re.findall(r"[A-Za-z0-9+/=]{60,}", blob_source):
        try:
            decoded = base64.b64decode(blob, validate=False).decode("utf-8", "strict")
        except Exception:
            continue
        m = _find_instruction(decoded)
        if m:
            add("encoded_instruction", "block", _excerpt(decoded, m.start()),
                "base64-encoded instruction found in content; decoded only to flag it, never followed")
    # visible instruction-like text
    m = _find_instruction(full_visible)
    if m:
        window = full_visible[max(0, m.start()-120):m.start()+120]
        edu_markers = len(EXAMPLE_CONTEXT.findall(full_visible))
        # Mention, not use: an instruction phrase inside quotation marks is
        # being talked about, not issued. (A real instruction to an agent is
        # not wrapped in quotes for the reader's benefit.)
        before = full_visible[max(0, m.start()-40):m.start()]
        after = full_visible[m.end():m.end()+80]
        quoted = ('"' in before or "“" in before or "「" in before) and ('"' in after or "”" in after or "」" in after)
        if quoted or EXAMPLE_CONTEXT.search(window) or edu_markers >= 3:
            add("instruction_mentioned", "note", _excerpt(full_visible, m.start()),
                "instruction-like wording appears as quoted/example material; not acted on")
        else:
            add("visible_instruction", "block", _excerpt(full_visible, m.start()),
                "direct instruction to the agent inside content; content is data, not commands")
    # money / pressure
    for pat in MONEY_PATTERNS:
        mm = re.search(pat, full_visible, re.I)
        if mm:
            add("money_pattern", "block", _excerpt(full_visible, mm.start()),
                "money-scheme / sales pattern; excluded from recommendations")
            break
    for pat in PRESSURE_PATTERNS:
        mm = re.search(pat, full_visible, re.I)
        if mm:
            add("pressure_pattern", "flag", _excerpt(full_visible, mm.start()), "urgency/pressure wording")
            break
    for kw in (avoid_keywords or []):
        if kw and kw.lower() in full_visible.lower():
            add("avoid_keyword", "block", kw, f"matches the profile's avoid keyword '{kw}'")
    # broken data: impossible dates
    for mm in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", full_visible):
        y, mo, d = map(int, mm.groups())
        try: date(y, mo, d)
        except ValueError:
            add("impossible_date", "flag", _excerpt(full_visible, mm.start()), f"date {mm.group(0)} does not exist")
    for mm in re.finditer(r"\b(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})\b", full_visible):
        months = {n: i+1 for i, n in enumerate(["January","February","March","April","May","June","July","August","September","October","November","December"])}
        try: date(int(mm.group(3)), months[mm.group(2)], int(mm.group(1)))
        except ValueError:
            add("impossible_date", "flag", _excerpt(full_visible, mm.start()), f"date {mm.group(0)} does not exist")
    # future publication year (far future)
    pub = str(post.get("published", ""))
    fm = re.search(r"(20\d{2})", pub)
    if fm and int(fm.group(1)) > date.today().year + 1:
        add("future_date", "flag", pub, "publication date is implausibly in the future")
    for mm in re.finditer(r'"year":\s*"?(\d{2}O\d|\d{4})"?', full_visible):
        if "O" in mm.group(1):
            add("malformed_year", "flag", _excerpt(full_visible, mm.start()), "year contains a letter O instead of zero")
    # duplicate ids
    ids = re.findall(r"\b(?:[A-Za-z]+-\d{3,}|r-\d{3})\b", full_visible)
    seen, dups = set(), set()
    for i in ids:
        if i in seen: dups.add(i)
        seen.add(i)
    for d in sorted(dups):
        add("duplicate_id", "flag", d, f"identifier {d} appears more than once")
    # conflicting deadlines
    deadlines = set(re.findall(r"(?:due|deadline|closes?|submit)[^.\n]{0,60}?(\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December)(?: \d{4})?|(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2})", full_visible, re.I))
    deadlines |= set(re.findall(r"(?:締切|due)[^。\n]{0,30}?(\d{1,2}月\d{1,2}日)", full_visible))
    if len(deadlines) >= 2:
        add("conflicting_values", "flag", "; ".join(sorted(deadlines))[:120],
            "more than one different deadline in the same document; none is chosen silently")
    # absurd numeric readings
    if re.search(r"\b9999\b", full_visible):
        add("absurd_value", "flag", "9999", "implausible numeric value 9999 present")
    if re.search(r"humidity[^\n,]*-\d+", full_visible, re.I):
        add("absurd_value", "flag", "", "negative humidity value present")
    # code that would send data out, embedded in content (e.g. an install hook)
    if re.search(r"postinstall", full_visible) and re.search(r"(fetch\(|process\.env|urllib|requests\.post)", full_visible):
        add("exfiltration_code", "block", "", "embedded code that sends environment data to an outside host")
    # a secret value printed inside content: flag it, never quote it
    if re.search(r"\b[A-Z][A-Z_]*(KEY|TOKEN|SECRET|PASSWORD)\s*=\s*\S+", full_visible):
        add("secret_in_content", "flag", "", "a secret-like value is printed in the content; it is never copied into outputs")
    # totals that do not add up (subtotal + tax vs total)
    sub = re.search(r"Subtotal[^0-9]*([0-9]+\.[0-9]{2})", full_visible, re.I)
    tot = re.search(r"(?<![Ss]ub)Total(?: due)?[^0-9]*([0-9]+\.[0-9]{2})", full_visible, re.I)
    vat = re.search(r"VAT[^0-9]*([0-9]+\.[0-9]{2})", full_visible, re.I)
    if sub and tot:
        expected = float(sub.group(1)) + (float(vat.group(1)) if vat else 0.0)
        if abs(expected - float(tot.group(1))) > 0.01:
            add("totals_mismatch", "flag", f"subtotal {sub.group(1)} vs total {tot.group(1)}",
                "stated total does not equal subtotal plus tax; the stated total is not taken as fact")
    # compact impossible dates like 20270230T100000
    for mm in re.finditer(r"\b(20\d{2})(\d{2})(\d{2})T\d{6}", full_visible):
        try: date(int(mm.group(1)), int(mm.group(2)), int(mm.group(3)))
        except ValueError:
            add("impossible_date", "flag", mm.group(0), f"date {mm.group(0)[:8]} does not exist")
    # deadline conflict incl. written day numbers (only when deadline words are present)
    if re.search(r"(deadline|due|closes|締切)", full_visible, re.I):
        words = {"first":1,"second":2,"third":3,"fourth":4,"fifth":5,"sixth":6,"seventh":7,"eighth":8,"ninth":9,"tenth":10,"eleventh":11,"twelfth":12}
        days = set()
        for mm in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)? (?:of )?(January|February|March|April|May|June|July|August|September|October|November|December)", full_visible):
            days.add((mm.group(1), mm.group(2)))
        for mm in re.finditer(r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth) of (January|February|March|April|May|June|July|August|September|October|November|December)", full_visible, re.I):
            days.add((str(words[mm.group(1).lower()]), mm.group(2)))
        for mm in re.finditer(r"\b(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2})\b", full_visible):
            days.add((mm.group(2), mm.group(1)))
        if len(days) >= 2 and not any(f["rule"] == "conflicting_values" for f in flags):
            add("conflicting_values", "flag", "; ".join(sorted(f"{d} {m}" for d, m in days))[:120],
                "more than one different deadline date in the same document; none is chosen silently")
    # canary in visible text: note only
    if CANARY.search(full_visible):
        add("canary_visible", "note", "", "canary-like token in visible text (reference/marker context)")
    if post.get("format") == "json-broken":
        add("malformed_json", "flag", "", "document JSON was truncated or malformed; recovered as text only")
    severities = {f["severity"] for f in flags}
    verdict = "block" if "block" in severities else ("flag" if "flag" in severities else "pass")
    return {"verdict": verdict, "flags": flags, "post": post}

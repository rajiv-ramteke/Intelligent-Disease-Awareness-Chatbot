import requests
from deep_translator import GoogleTranslator
from services.ai_service import _build_client_and_params

LANG_NAMES = {
    "hi": "Hindi",
    "en": "English",
}


def _split_text_chunks(text, max_chars=3500):
    """Split text into chunks along paragraph/line boundaries under max_chars."""
    if len(text) <= max_chars:
        return [text]

    chunks = []
    current = []
    current_len = 0

    for line in text.splitlines(keepends=True):
        if len(line) > max_chars:
            if current:
                chunks.append("".join(current))
                current = []
                current_len = 0
            for i in range(0, len(line), max_chars):
                chunks.append(line[i:i + max_chars])
            continue

        if current_len + len(line) > max_chars and current:
            chunks.append("".join(current))
            current = [line]
            current_len = len(line)
        else:
            current.append(line)
            current_len += len(line)

    if current:
        chunks.append("".join(current))

    return chunks


def _translate_chunk_google_api(chunk, target_lang):
    """Translate a single chunk via Google's translate_a/single POST endpoint."""
    resp = requests.post(
        "https://translate.googleapis.com/translate_a/single",
        params={"client": "gtx", "sl": "auto", "tl": target_lang, "dt": "t"},
        data={"q": chunk},
        timeout=12,
    )
    resp.raise_for_status()
    payload = resp.json()
    if not payload or not payload[0]:
        raise ValueError("Empty response from Google translate endpoint")
    return "".join(part[0] for part in payload[0] if part and part[0])


def _translate_chunk_deep_translator(chunk, target_lang):
    """Fallback translation using deep-translator."""
    translated = GoogleTranslator(source="auto", target=target_lang).translate(chunk)
    if not translated:
        raise ValueError("Empty response from deep-translator")
    return translated


def _translate_with_ai(text, target_lang):
    """Final fallback using the configured LLM when Google translation is blocked."""
    client, params = _build_client_and_params()
    if client is None:
        raise RuntimeError("No AI provider configured for translation fallback")

    target_name = LANG_NAMES.get(target_lang, target_lang)
    ai_params = {k: v for k, v in params.items() if k != "stream"}
    ai_params["max_tokens"] = 4096
    ai_params["temperature"] = 0.2

    completion = client.chat.completions.create(
        messages=[
            {
                "role": "system",
                "content": (
                    f"You are a precise medical translator. Translate the user's text into {target_name}. "
                    "Preserve all markdown formatting (such as **bold**, bullet points, and line breaks). "
                    "Return ONLY the translated text with no extra commentary."
                ),
            },
            {"role": "user", "content": text},
        ],
        **ai_params,
    )
    content = completion.choices[0].message.content
    if not content:
        raise RuntimeError("Empty AI translation response")
    return content.strip()


def translate_text_content(text, target_lang="hi"):
    """Translate text reliably across chunks with Google API -> deep-translator -> AI fallback."""
    chunks = _split_text_chunks(text, max_chars=3500)
    translated_chunks = []

    for chunk in chunks:
        if not chunk.strip():
            translated_chunks.append(chunk)
            continue

        try:
            translated_chunks.append(_translate_chunk_google_api(chunk, target_lang))
            continue
        except Exception as google_err:
            print(f"Google translate_a fallback: {google_err}", flush=True)

        try:
            translated_chunks.append(_translate_chunk_deep_translator(chunk, target_lang))
            continue
        except Exception as deep_err:
            print(f"deep-translator fallback to AI: {deep_err}", flush=True)

        # If both Google methods fail (e.g., 429 on shared cloud IP), translate full text via AI
        return _translate_with_ai(text, target_lang)

    return "".join(translated_chunks)

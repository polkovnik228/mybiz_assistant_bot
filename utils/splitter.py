def split_text(text, chunk_size=3500):
    chunks = []
    while len(text) > chunk_size:
        idx = text.rfind(" ", 0, chunk_size)
        if idx == -1:
            idx = chunk_size
        chunks.append(text[:idx])
        text = text[idx:]
    chunks.append(text)
    return chunks

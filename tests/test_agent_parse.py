from apps.agent.service import parse_blocks


def test_parse_blocks_json():
    blocks = parse_blocks('{"blocks":[{"type":"text","markdown":"Hello **world**"}]}')
    assert blocks is not None
    assert blocks[0].markdown.startswith("Hello")


def test_parse_blocks_fenced():
    blocks = parse_blocks('```json\n{"blocks":[{"type":"text","markdown":"Hi"}]}\n```')
    assert blocks is not None


def test_parse_blocks_invalid():
    assert parse_blocks("not json") is None

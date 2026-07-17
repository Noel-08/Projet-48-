from mini_request import content_length, parse_headers


def test_parse_headers_basic():
    raw = ["Host: example.com", "Accept: application/json"]
    assert parse_headers(raw) == {
        "Host": "example.com",
        "Accept": "application/json",
    }


def test_parse_headers_empty_list():
    assert parse_headers([]) == {}


def test_parse_headers_none_input():
    # requête sans en-têtes : ne doit pas planter
    assert parse_headers(None) == {}


def test_content_length_no_headers():
    assert content_length(None) == 0

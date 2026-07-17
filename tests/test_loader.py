from patchpilot.data_processing.bugsinpy_loader import (
    BugsInPyLoader,
    parse_bug_info,
    parse_patch,
)


def test_parse_bug_info():
    info = parse_bug_info(
        'python_version="3.9.0"\ntest_file="a/b/test_x.py"\nbuggy_commit_id="abc"'
    )
    assert info["python_version"] == "3.9.0"
    assert info["test_file"] == "a/b/test_x.py"
    assert info["buggy_commit_id"] == "abc"


def test_parse_patch_extracts_files_and_code():
    patch = (
        "diff --git a/pkg/mod.py b/pkg/mod.py\n"
        "--- a/pkg/mod.py\n"
        "+++ b/pkg/mod.py\n"
        "@@ -1,2 +1,2 @@\n"
        "-    return x / y\n"
        "+    return x / y if y else 0\n"
    )
    files, buggy, fixed = parse_patch(patch)
    assert files == ["pkg/mod.py"]
    assert "return x / y" in buggy
    assert "if y else 0" in fixed


def test_loader_iterates_bugs(mini_dataset):
    loader = BugsInPyLoader(mini_dataset)
    assert loader.load_projects() == ["demolib", "webutils"]
    bugs = list(loader.iter_bugs())
    assert len(bugs) == 3
    by_id = {b.id: b for b in bugs}
    assert by_id["demolib_1"].changed_files == ["demolib/request.py"]
    assert by_id["demolib_2"].test_file == "demolib/tests/test_stats.py"
    assert "config.get" in by_id["webutils_1"].fixed_code

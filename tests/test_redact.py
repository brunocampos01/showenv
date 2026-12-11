from showenv.redact import redact


def test_hides_password_in_url_but_keeps_user():
    line = "pkg @ git+https://alice:s3cret@github.com/org/repo.git@v1"
    assert redact(line) == "pkg @ git+https://alice:****@github.com/org/repo.git@v1"


def test_hides_token_used_as_url_user():
    line = "https://ghp_abc123XYZ@github.com/org/repo.git"
    assert redact(line) == "https://****@github.com/org/repo.git"


def test_keeps_ssh_user_which_is_not_a_secret():
    line = "git+ssh://git@github.com/org/repo.git"
    assert redact(line) == line


def test_leaves_text_without_credentials_untouched():
    line = "requests==2.32.3"
    assert redact(line) == line


def test_abbreviates_home_directory():
    assert redact("/home/alice/venv/bin/python", home="/home/alice") == "~/venv/bin/python"


def test_abbreviates_windows_home_in_paths_and_file_urls():
    home = r"C:\Users\alice"
    assert redact(r"C:\Users\alice\venv\python.exe", home=home) == r"~\venv\python.exe"
    assert redact("file:///C:/Users/alice/src/pkg", home=home) == "file:///~/src/pkg"


def test_does_not_abbreviate_a_longer_folder_name_that_starts_like_home():
    assert redact("/home/alicex/project", home="/home/alice") == "/home/alicex/project"


def test_root_home_does_not_mangle_paths():
    assert redact("/usr/bin/python", home="/") == "/usr/bin/python"
    assert redact(r"C:\Python\python.exe", home="C:\\") == r"C:\Python\python.exe"

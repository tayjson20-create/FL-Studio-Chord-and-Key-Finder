from fl_chord_key.__main__ import main


def test_main_without_audio_prints_version_and_exits_zero(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "fl-chord-key 0.1.0" in out
    assert "key/scale" in out


def test_main_with_audio_path_exits_nonzero_until_loader_exists(capsys):
    assert main(["loop.wav"]) == 1
    err = capsys.readouterr().err
    assert "loop.wav" in err
    assert "not implemented" in err.lower()

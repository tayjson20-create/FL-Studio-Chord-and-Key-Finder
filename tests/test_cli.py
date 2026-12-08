"""Smoke tests for the CLI entry point.

These do not analyze audio yet. They only check that `main()` behaves
predictably before the pipeline is wired up — useful as a learning
baseline and as a guard against breaking the command-line interface.
"""

from fl_chord_key.__main__ import main


def test_main_without_audio_prints_version_and_exits_zero(capsys):
    """With no args, print status to stdout and exit successfully (0)."""
    assert main([]) == 0
    # capsys captures what was printed during the call above.
    out = capsys.readouterr().out
    assert "fl-chord-key 0.1.0" in out
    assert "key/scale" in out


def test_main_with_audio_path_exits_nonzero_until_loader_exists(capsys):
    """Passing a path should fail clearly until audio loading exists."""
    assert main(["loop.wav"]) == 1
    err = capsys.readouterr().err
    assert "loop.wav" in err
    assert "not implemented" in err.lower()

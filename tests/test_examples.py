import pathlib

import pytest
from mktestdocs import check_md_file


@pytest.mark.parametrize("fpath", pathlib.Path("docs/examples").glob("*.md"), ids=str)
def test_examples_sequential(fpath):
    """Test that all example markdown files execute correctly."""
    check_md_file(fpath=fpath, memory=True)

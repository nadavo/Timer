#!/bin/bash
set -x
PACKAGE=syct-0.5.0*
pip install --upgrade build twine
python -m build
python -m twine upload dist/${PACKAGE}

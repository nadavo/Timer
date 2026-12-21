#!/bin/bash
set -x
PACKAGE=syct-1.0.0*
pip install --upgrade build twine
python -m build
python -m twine upload dist/${PACKAGE}

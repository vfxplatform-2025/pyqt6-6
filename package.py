# -*- coding: utf-8 -*-
import os

name        = "pyqt6"
version     = "6.9.1"
authors     = ["Riverbank Computing"]
description = "Python bindings for Qt6"

variants = [
    ["python-3"],
]

requires = [
    "qt-6.9.1",
    "sip-6.12.0",
]

build_requires = [
    "gcc-11.5.0",
    "pyqt_builder-1.18.2",
]

build_command = "python {root}/rezbuild.py install"

def commands():
    env.PATH.prepend("{root}/bin")
    env.PYTHONPATH.prepend("{root}/lib/python3/site-packages")
    env.LD_LIBRARY_PATH.prepend("{root}/lib")

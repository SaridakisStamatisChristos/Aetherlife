"""Opt-in native extension; ordinary installs retain the pure Python wheel."""
import os
import sys
from setuptools import Extension, setup

extensions = []
if os.environ.get('AETHERLIFE_BUILD_NATIVE') == '1':
    flags = ['/O2'] if sys.platform == 'win32' else ['-O3', '-std=c++11']
    extensions.append(Extension('aetherlife._native', ['aetherlife/native.cpp'],
                                language='c++', extra_compile_args=flags))
setup(ext_modules=extensions)

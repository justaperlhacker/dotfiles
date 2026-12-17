" Bython syntax: Python highlighting plus brace-suite punctuation.
" Loaded for filetype=bython (see ftdetect/bython.lua).

if exists("b:current_syntax")
  finish
endif

runtime! syntax/python.vim
unlet! b:current_syntax

syn match bythonBrace /[{}]/
hi def link bythonBrace Delimiter

let b:current_syntax = "bython"

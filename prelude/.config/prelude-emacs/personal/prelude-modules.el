;;; prelude-modules.el --- A listing of modules to load on startup  -*- lexical-binding: t; -*-
;;
;; Copyright © 2011-2026 Bozhidar Batsov
;;
;; Author: Bozhidar Batsov <bozhidar@batsov.com>
;; URL: https://github.com/bbatsov/prelude

;; This file is not part of GNU Emacs.

;;; Commentary:

;; Prelude modules enabled for this setup. Kept in sync with the Doom Emacs
;; config in ~/.config/doom/init.el: vertico/corfu and the languages used
;; there (C, Emacs Lisp, Lua, Perl, Python, shell, Swift, YAML), plus Zig.
;; C3 (c3-ts-mode) and Raku (raku-mode) are wired up in personal.el. Evil is
;; intentionally not enabled.

;;; Code:

;;; General productivity tools

(require 'prelude-vertico) ;; A powerful, yet simple, alternative to ivy
(require 'prelude-corfu)   ;; Lightweight in-buffer completion (matches Doom's corfu)

;;; Org-mode

(require 'prelude-org)

;;; Programming languages support

;; Ensure rainbow-mode is installed before `prelude-emacs-lisp' loads its
;; setup hook: installing a package opens its pkg.el in `emacs-lisp-mode',
;; which calls `rainbow-mode' before the package is available on a fresh
;; install and breaks the autoload generation.
(use-package rainbow-mode
  :ensure t
  :defer t)

(require 'prelude-c)
(require 'prelude-emacs-lisp)
(require 'prelude-lisp) ;; Common setup for Lisp-like languages
(require 'prelude-lua)
(require 'prelude-perl)
(require 'prelude-python)
(require 'prelude-shell)
(require 'prelude-swift)
(require 'prelude-yaml)
(require 'prelude-zig)

(provide 'prelude-modules)
;;; prelude-modules.el ends here

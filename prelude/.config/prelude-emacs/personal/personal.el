;;; personal.el --- Personal Prelude configuration  -*- lexical-binding: t; -*-

;; Prelude loads every .el file in ~/.config/prelude-emacs/personal/.
;; Settings below mirror the non-Doom-specific parts of
;; ~/.config/doom/config.el.

;;; Code:

;;; Fonts (GUI only; terminal Emacs ignores these)

(setq personal-font-size
      (pcase (downcase (or (system-name) ""))
        ("blackslate" 24)  ; 2K laptop: bump size for readability
        (_ 16)))

(when (display-graphic-p)
  (set-frame-font (font-spec :family "BerkeleyMono Nerd Font"
                             :size personal-font-size
                             :weight 'medium)
                  t t)
  (set-face-attribute 'variable-pitch nil
                      :family "Fira Sans"
                      :height (* personal-font-size 10)))

;;; Misc UI/editor settings

(setq org-directory "~/org/")

;;; Cursor configuration

(setq-default cursor-type '(bar . 2))
(setq cursor-in-non-selected-windows nil)

(defun personal-update-cursor-style ()
  "Dynamically adjust cursor based on buffer state."
  (cond
   (buffer-read-only (setq cursor-type 'box))         ; Read-only = Box
   (overwrite-mode   (setq cursor-type '(hbar . 2)))  ; Overwrite = Underbar
   (t                (setq cursor-type '(bar . 2))))) ; Default = Vertical Bar

(add-hook 'overwrite-mode-hook #'personal-update-cursor-style)
(add-hook 'read-only-mode-hook #'personal-update-cursor-style)
(add-hook 'post-command-hook
          (lambda ()
            (when (fboundp 'personal-update-cursor-style)
              (personal-update-cursor-style))))

;;; File browser: Treemacs sidebar (F9 toggles, like Doom)

(use-package treemacs
  :ensure t
  :bind ("<f9>" . treemacs)
  :config
  (setq treemacs-width 35
        treemacs-tag-follow-delay 0.8)
  (treemacs-follow-mode +1)
  (treemacs-filewatch-mode +1)
  (treemacs-tag-follow-mode +1)
  (treemacs-hide-gitignored-files-mode +1))

;;; Tabs: built-in tab bar

(require 'tab-bar)
(customize-set-variable 'tab-bar-show 1) ; hide when only one tab, show with 2+
(tab-bar-mode +1)
(tab-bar-history-mode +1)

;;; Mode line: doom-modeline (same as Doom)

(use-package doom-modeline
  :ensure t
  :init (doom-modeline-mode 1)
  :custom
  (doom-modeline-height 25)
  (doom-modeline-icon t)
  (doom-modeline-buffer-file-name-style 'truncate-upto-project))

;;; Markdown: tree-sitter mode with rendered-style display

(use-package markdown-mode
  :ensure t
  :defer t)

;; Emacs 31 ships markdown-ts-mode without an autoload, so load it explicitly.
(require 'markdown-ts-mode)
(require 'markdown-ts-mode-x)

;; Emacs 31's markdown-ts-mode gives rendered bullets, checkboxes, rules,
;; aligned tables, native code-block fontification and optional markup hiding.
(add-to-list 'auto-mode-alist '("\\.m\\(?:d\\|arkdown\\)\\'" . markdown-ts-mode))
(add-to-list 'auto-mode-alist '("/README\\(?:\\.md\\)?\\'" . markdown-ts-mode))

(with-eval-after-load 'markdown-ts-mode
  (setq-default markdown-ts-hide-markup t
                markdown-ts-inline-images t
                markdown-ts-fontify-code-blocks-natively t)
  ;; Make heading levels visually distinct (GUI scales; TUI uses bold/color).
  (dolist (spec '((markdown-ts-heading-1 . 1.5)
                  (markdown-ts-heading-2 . 1.35)
                  (markdown-ts-heading-3 . 1.25)
                  (markdown-ts-heading-4 . 1.15)
                  (markdown-ts-heading-5 . 1.08)
                  (markdown-ts-heading-6 . 1.0)))
    (set-face-attribute (car spec) nil :height (cdr spec) :weight 'bold)))

;; `M-x markdown-ts-convert' exports via pandoc and opens the result in eww.
(setq markdown-ts-default-converter '(html . pandoc))

;;; File mode associations from the Doom config

(add-to-list 'auto-mode-alist '("\\.config/bash/" . sh-mode))
(add-to-list 'auto-mode-alist '("\\.profile\\'" . sh-mode))
(add-to-list 'auto-mode-alist '("\\.bash_aliases\\'" . sh-mode))
(add-to-list 'auto-mode-alist '("\\.bashrc\\'" . sh-mode))
(add-to-list 'auto-mode-alist '("\\.bash_profile\\'" . sh-mode))
(add-to-list 'auto-mode-alist '("\\.inputrc\\'" . conf-mode))

;;; C3: c3-ts-mode + c3ls via Eglot

(add-to-list 'load-path (expand-file-name "lisp" prelude-personal-dir))
(add-to-list 'treesit-language-source-alist
             '(c3 "https://github.com/c3lang/tree-sitter-c3"))
(require 'c3-ts-mode)

(with-eval-after-load 'eglot
  (add-to-list 'eglot-server-programs
               '(c3-ts-mode . ("c3ls" "--stdio"))))

(add-hook 'c3-ts-mode-hook #'prelude-lsp-enable)

;;; Python: prefer basedpyright over Eglot's default pylsp (as in Neovim)

(with-eval-after-load 'eglot
  (let ((mason (expand-file-name "~/.local/share/nvim/mason/bin/basedpyright-langserver")))
    (add-to-list 'eglot-server-programs
                 (cons '(python-mode python-ts-mode)
                       (eglot-alternatives
                        (list '("basedpyright-langserver" "--stdio")
                              (list mason "--stdio")))))))

;;; Raku: raku-mode + raku-navigator via Eglot

(defun personal-raku-path ()
  "Return the Raku executable, falling back to the active rakubrew toolchain."
  (or (executable-find "raku")
      (let ((current (expand-file-name "~/.rakubrew/CURRENT")))
        (when (file-readable-p current)
          (let ((bin (expand-file-name
                      (format "~/.rakubrew/versions/%s/install/bin/raku"
                              (string-trim
                               (with-temp-buffer
                                 (insert-file-contents current)
                                 (buffer-string)))))))
            (and (file-executable-p bin) bin))))))

(use-package raku-mode
  :ensure t
  :defer t)

(with-eval-after-load 'eglot
  (add-to-list 'eglot-server-programs
               '(raku-mode . ("raku-navigator" "--stdio"))))

(defun personal-raku-setup ()
  "Set up a Raku buffer with raku-navigator and Eglot."
  (let ((raku (personal-raku-path)))
    (when raku
      (setq-local eglot-workspace-configuration
                  `(:raku (:rakuPath ,raku)))))
  (prelude-lsp-enable))

(add-hook 'raku-mode-hook #'personal-raku-setup)

;;; Perl: perllsp over Eglot (cargo install perllsp)

(with-eval-after-load 'eglot
  (add-to-list 'eglot-server-programs
               '(((cperl-mode :language-id "perl")
                  (perl-mode :language-id "perl"))
                 . ("perllsp" "--stdio"))))

(add-hook 'cperl-mode-hook #'prelude-lsp-enable)
(add-hook 'perl-mode-hook #'prelude-lsp-enable)

(provide 'personal)
;;; personal.el ends here

;;; 10-kanso-theme.el --- Register the local Kanso themes -*- lexical-binding: t; -*-

;; Prelude reads `prelude-theme' while loading its core, so register the
;; local themes and select the Kanso light/dark pair here.

(add-to-list 'custom-theme-load-path
             (expand-file-name "themes" prelude-personal-dir))

(setq prelude-theme '(kanso-light . kanso))

(provide '10-kanso-theme)
;;; 10-kanso-theme.el ends here

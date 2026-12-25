(define (sum a b) (+ a b))

(define (main args)
  (display (string-append "fca scheme " (number->string (sum 40 2))))
  (newline))

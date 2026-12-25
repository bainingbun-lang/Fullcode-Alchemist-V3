CC ?= cc
CFLAGS ?= -O2

fca_make: main.o sum.o
	$(CC) $(LDFLAGS) -o $@ $^

clean:
	rm -f fca_make *.o

.PHONY: clean

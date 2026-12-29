#pragma once
#include <pthread.h>
#include <unistd.h>
#ifndef PTHREAD_CANCELED
#define PTHREAD_CANCELED ((void *)-1)
#endif
int fca_create(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
int fca_cancel(pthread_t);
void fca_testcancel(void);
int fca_usleep(useconds_t);
unsigned fca_sleep(unsigned);
int fca_nanosleep(const struct timespec *, struct timespec *);
#define pthread_create fca_create
#define pthread_cancel fca_cancel
#define pthread_testcancel fca_testcancel
#define usleep fca_usleep
#define sleep fca_sleep
#define nanosleep fca_nanosleep

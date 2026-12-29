#include <errno.h>
#include <stdbool.h>
#include <stdlib.h>
#include <time.h>
#include "include/fca_cancel.h"
#undef pthread_create
#undef usleep
#undef sleep
#undef nanosleep

struct worker {
    pthread_t thread;
    void *(*start)(void *);
    void *arg;
    bool cancelled;
    struct worker *next;
};

static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static struct worker *workers;

static void forget(void *data)
{
    pthread_mutex_lock(&lock);
    struct worker **slot=&workers;
    while (*slot && *slot!=data) slot=&(*slot)->next;
    if (*slot) *slot=(*slot)->next;
    pthread_mutex_unlock(&lock);
    free(data);
}

static void *run(void *data)
{
    struct worker *worker=data;
    void *result;
    pthread_cleanup_push(forget,data);
    result=worker->start(worker->arg);
    pthread_cleanup_pop(1);
    return result;
}

int fca_create(pthread_t *thread, const pthread_attr_t *attr, void *(*start)(void *), void *arg)
{
    struct worker *worker=calloc(1,sizeof(*worker));
    if (!worker) return EAGAIN;
    worker->start=start;
    worker->arg=arg;
    pthread_mutex_lock(&lock);
    int status=pthread_create(thread,attr,run,worker);
    if (status) free(worker);
    else {
        worker->thread=*thread;
        worker->next=workers;
        workers=worker;
    }
    pthread_mutex_unlock(&lock);
    return status;
}

int fca_cancel(pthread_t thread)
{
    int status=ESRCH;
    pthread_mutex_lock(&lock);
    for (struct worker *w=workers; w; w=w->next)
        if (pthread_equal(w->thread,thread)) {
            w->cancelled=true;
            status=0;
            break;
        }
    pthread_mutex_unlock(&lock);
    return status;
}

void fca_testcancel(void)
{
    bool cancelled=false;
    pthread_mutex_lock(&lock);
    for (struct worker *w=workers; w; w=w->next)
        if (pthread_equal(w->thread,pthread_self())) {
            cancelled=w->cancelled;
            break;
        }
    pthread_mutex_unlock(&lock);
    if (cancelled) pthread_exit(PTHREAD_CANCELED);
}

int fca_usleep(useconds_t us)
{
    fca_testcancel();
    int status=usleep(us);
    fca_testcancel();
    return status;
}

unsigned fca_sleep(unsigned seconds)
{
    fca_testcancel();
    unsigned left=sleep(seconds);
    fca_testcancel();
    return left;
}

int fca_nanosleep(const struct timespec *duration, struct timespec *left)
{
    fca_testcancel();
    int status=nanosleep(duration,left);
    fca_testcancel();
    return status;
}

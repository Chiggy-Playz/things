#ifndef THREAD_H
#define THREAD_H

#include <openthread/coap.h>

typedef void (*thread_connected_cb_t)(void);

int thread_init(void);
void thread_coap_add_resource(otCoapResource *resource);

/* Calls cb exactly once, the first time this device attaches to the
 * Thread network (role becomes child/router/leader). */
void thread_on_connected(thread_connected_cb_t cb);

/* Fire-and-forget CoAP POST of {"cap":"<cap>","event":"<event>"} to
 * CONFIG_THING_EVENT_ADDR:CONFIG_THING_EVENT_PORT - the reverse direction
 * of everything else in this codebase (the node calling out, instead of
 * answering a request). No-op if CONFIG_THING_EVENT_ADDR is unset (""). */
void thread_send_event(const char *cap, const char *event);

#endif /* THREAD_H */

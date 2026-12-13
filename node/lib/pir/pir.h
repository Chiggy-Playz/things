#ifndef PIR_H
#define PIR_H

/* AM312 PIR motion sensor. Each rising edge on the pir0 pin (after the
 * warm-up period) sends thread_send_event("pir", "motion") to
 * CONFIG_THING_EVENT_ADDR - the same push path the button uses. Only
 * "motion" is ever sent; the Home Assistant side decides when it is over.
 */
int pir_init(void);

#endif /* PIR_H */

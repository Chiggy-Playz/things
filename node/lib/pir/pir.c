#include <zephyr/kernel.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/sys/printk.h>

#include "pir/pir.h"
#include "thread/thread.h"

#if !DT_NODE_EXISTS(DT_ALIAS(pir0))
#error "pir: no pir0 alias in devicetree - see boards/pir.overlay"
#endif

/* AM312 output: push-pull, idles low, goes high while it sees motion (and
 * stays high for ~2 s after the last movement, retriggering while the
 * movement continues). The "pir0" alias is GPIO_ACTIVE_HIGH, so a rising
 * edge is "motion seen" - see the board overlay for the actual pin. */
static const struct gpio_dt_spec pir_pin = GPIO_DT_SPEC_GET(DT_ALIAS(pir0), gpios);

static struct gpio_callback pir_cb_data;
static struct k_work pir_work;

/* The AM312 output is unstable for ~30 s after power-up; edges before then
 * are noise and are dropped. */
static atomic_t warmed_up;

static void warmup_done(struct k_work *work)
{
	ARG_UNUSED(work);
	atomic_set(&warmed_up, 1);
	printk("PIR: warm-up done\n");
}

static K_WORK_DELAYABLE_DEFINE(warmup_work, warmup_done);

/* Same path as the button: CoAP send can't happen in interrupt context, so
 * the ISR only queues this on the system workqueue. Nothing is sent for the
 * "off" side - the Home Assistant integration clears the sensor itself after
 * a quiet period, so the node never has to keep the radio awake for it. */
static void pir_work_handler(struct k_work *work)
{
	ARG_UNUSED(work);

	if (!atomic_get(&warmed_up)) {
		return;
	}

	printk("PIR: motion\n");
	thread_send_event("pir", "motion");
}

static void pir_isr(const struct device *dev, struct gpio_callback *cb, uint32_t pins)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(cb);
	ARG_UNUSED(pins);

	k_work_submit(&pir_work);
}

int pir_init(void)
{
	int rc;

	if (!gpio_is_ready_dt(&pir_pin)) {
		printk("PIR: GPIO not ready\n");
		return -1;
	}

	/* Push-pull output on the sensor side; no pull resistor wanted. */
	rc = gpio_pin_configure_dt(&pir_pin, GPIO_INPUT);
	if (rc < 0) {
		printk("PIR: pin configure failed (%d)\n", rc);
		return rc;
	}

	k_work_init(&pir_work, pir_work_handler);
	gpio_init_callback(&pir_cb_data, pir_isr, BIT(pir_pin.pin));
	gpio_add_callback(pir_pin.port, &pir_cb_data);

	rc = gpio_pin_interrupt_configure_dt(&pir_pin, GPIO_INT_EDGE_TO_ACTIVE);
	if (rc < 0) {
		printk("PIR: interrupt configure failed (%d)\n", rc);
		return rc;
	}

	k_work_schedule(&warmup_work, K_SECONDS(CONFIG_PIR_WARMUP_SECONDS));

	printk("PIR: ready on %s pin %d, ignoring motion for %d s\n", pir_pin.port->name,
	       pir_pin.pin, CONFIG_PIR_WARMUP_SECONDS);
	return 0;
}

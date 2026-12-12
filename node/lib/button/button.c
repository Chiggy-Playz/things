#include <zephyr/kernel.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/sys/printk.h>

#include "button/button.h"
#include "thread/thread.h"

/* Momentary switch to GND; the board's own pull-up holds the pin high
 * otherwise (GPIO_ACTIVE_LOW in the "button0" alias - see the board
 * overlay for whichever pin this is actually wired to). */
static const struct gpio_dt_spec button = GPIO_DT_SPEC_GET(DT_ALIAS(button0), gpios);

/* A cheap mechanical switch bounces for a few ms after each transition -
 * without this, one physical press would fire thread_send_event() several
 * times. Debounce by deferring to the workqueue and re-checking the pin
 * once it's had time to settle, rather than trying to filter edges in the
 * ISR itself. */
#define DEBOUNCE_MS 30

static struct gpio_callback button_cb_data;
static struct k_work_delayable debounce_work;

static void debounce_work_handler(struct k_work *work)
{
	ARG_UNUSED(work);

	if (gpio_pin_get_dt(&button) != 1) {
		return; /* bounced back up before settling - not a real press */
	}

	printk("Button: pressed\n");
	thread_send_event("button", "pressed");
}

static void button_isr(const struct device *dev, struct gpio_callback *cb, uint32_t pins)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(cb);
	ARG_UNUSED(pins);

	/* CoAP send can't happen in interrupt context; (re)schedule the
	 * debounce check instead - any further bounce just pushes the
	 * deadline back rather than queuing extra work. */
	k_work_reschedule(&debounce_work, K_MSEC(DEBOUNCE_MS));
}

int button_init(void)
{
	int rc;

	if (!gpio_is_ready_dt(&button)) {
		printk("Button: GPIO not ready\n");
		return -1;
	}

	rc = gpio_pin_configure_dt(&button, GPIO_INPUT);
	if (rc < 0) {
		printk("Button: configure failed (%d)\n", rc);
		return rc;
	}

	rc = gpio_pin_interrupt_configure_dt(&button, GPIO_INT_EDGE_TO_ACTIVE);
	if (rc < 0) {
		printk("Button: interrupt configure failed (%d)\n", rc);
		return rc;
	}

	k_work_init_delayable(&debounce_work, debounce_work_handler);

	gpio_init_callback(&button_cb_data, button_isr, BIT(button.pin));
	gpio_add_callback(button.port, &button_cb_data);

	printk("Button: ready, watching for presses\n");
	return 0;
}

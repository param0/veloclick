#define _GNU_SOURCE
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <linux/uinput.h>
#include <math.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

#define MAX_EVDEV_FDS 64
#define MAX_SCRIPT_STEPS 512
#define MAX_COMBO_KEYS 6
#define VIRTUAL_MOUSE_NAME "veloclick-virtual-mouse"
#define VIRTUAL_KBD_NAME "veloclick-virtual-keyboard"
#define VIRTUAL_COMBO_NAME "veloclick-virtual-combo"

#define MOD_CTRL  (1 << 0)
#define MOD_ALT   (1 << 1)
#define MOD_SHIFT (1 << 2)
#define MOD_SUPER (1 << 3)

#define BTN_SCROLL_UP   10001
#define BTN_SCROLL_DOWN 10002

typedef enum {
    MODE_TOGGLE = 0,
    MODE_HOLD = 1
} click_mode_t;

typedef enum {
    STEP_KEY = 0,
    STEP_MOUSE = 1,
    STEP_WAIT = 2
} step_kind_t;

typedef struct {
    step_kind_t kind;
    int codes[MAX_COMBO_KEYS];
    int ncodes;
    double ms; // hold duration for KEY/MOUSE, or delay for WAIT
} script_step_t;

typedef struct {
    double cps;
    double interval_ms;
    bool use_interval_ms;
    double jitter_ms;
    double duration_sec;
    int button;             // BTN_LEFT/RIGHT/MIDDLE/SCROLL_* or KEY_*
    int target_mod;         // optional modifier mask for target keyboard key
    bool is_keyboard;
    bool hold_press;        // continuous hold while active
    bool double_click;
    int hotkey;
    int mod_mask;
    click_mode_t mode;
    long max_clicks;
    long hold_us;           // -1 = auto
    bool fixed_pos;
    int pos_x;
    int pos_y;
    int screen_w;
    int screen_h;
    bool start_active;
    long start_delay_ms;
    bool quiet;
    bool status_lines;
    const char *target_window; // NULL = uinput global, "auto" = lock active on F6, or "address:0x..."
    const char *script_path;
    script_step_t steps[MAX_SCRIPT_STEPS];
    int nsteps;
} config_t;

static atomic_bool g_running = true;
static atomic_bool g_clicking = false;
static atomic_uint_fast64_t g_total_clicks = 0;

static void handle_signal(int sig) {
    (void)sig;
    atomic_store(&g_clicking, false);
    atomic_store(&g_running, false);
}

static int parse_button(const char *s) {
    if (strcasecmp(s, "left") == 0 || strcasecmp(s, "l") == 0) return BTN_LEFT;
    if (strcasecmp(s, "right") == 0 || strcasecmp(s, "r") == 0) return BTN_RIGHT;
    if (strcasecmp(s, "middle") == 0 || strcasecmp(s, "m") == 0) return BTN_MIDDLE;
    if (strcasecmp(s, "scroll-up") == 0 || strcasecmp(s, "wheel-up") == 0) return BTN_SCROLL_UP;
    if (strcasecmp(s, "scroll-down") == 0 || strcasecmp(s, "wheel-down") == 0) return BTN_SCROLL_DOWN;
    return -1;
}

typedef struct {
    const char *name;
    int code;
} key_map_t;

static const key_map_t KEY_MAP[] = {
    {"f1", KEY_F1}, {"f2", KEY_F2}, {"f3", KEY_F3}, {"f4", KEY_F4},
    {"f5", KEY_F5}, {"f6", KEY_F6}, {"f7", KEY_F7}, {"f8", KEY_F8},
    {"f9", KEY_F9}, {"f10", KEY_F10}, {"f11", KEY_F11}, {"f12", KEY_F12},
    {"insert", KEY_INSERT}, {"home", KEY_HOME}, {"end", KEY_END},
    {"pageup", KEY_PAGEUP}, {"pagedown", KEY_PAGEDOWN}, {"pause", KEY_PAUSE},
    {"grave", KEY_GRAVE}, {"capslock", KEY_CAPSLOCK}, {"scrolllock", KEY_SCROLLLOCK},
    {"mouse4", BTN_SIDE}, {"side", BTN_SIDE},
    {"mouse5", BTN_EXTRA}, {"extra", BTN_EXTRA},
    {"middle", BTN_MIDDLE},
    {NULL, -1}
};

static int parse_hotkey(const char *s) {
    for (int i = 0; KEY_MAP[i].name != NULL; i++) {
        if (strcasecmp(s, KEY_MAP[i].name) == 0) return KEY_MAP[i].code;
    }
    char *end = NULL;
    long v = strtol(s, &end, 10);
    if (end && *end == '\0' && v > 0 && v < KEY_MAX) return (int)v;
    return -1;
}

static int load_script(config_t *cfg, const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) {
        perror("Failed to open script file");
        return -1;
    }
    char line[512];
    cfg->nsteps = 0;
    while (fgets(line, sizeof(line), f) && cfg->nsteps < MAX_SCRIPT_STEPS) {
        char *p = line;
        while (*p && isspace((unsigned char)*p)) p++;
        if (*p == '\0' || *p == '#') continue;

        char cmd[32] = {0};
        char arg1[128] = {0};
        double val = 0.0;
        int n = sscanf(p, "%31s %127s %lf", cmd, arg1, &val);
        if (n < 2) continue;

        script_step_t st;
        memset(&st, 0, sizeof(st));

        if (strcasecmp(cmd, "WAIT") == 0) {
            st.kind = STEP_WAIT;
            st.ms = atof(arg1);
            if (st.ms < 0) st.ms = 0;
            cfg->steps[cfg->nsteps++] = st;
        } else if (strcasecmp(cmd, "MOUSE") == 0) {
            int btn = parse_button(arg1);
            if (btn < 0) continue;
            st.kind = STEP_MOUSE;
            st.codes[0] = btn;
            st.ncodes = 1;
            st.ms = (n >= 3 && val >= 0) ? val : 15.0;
            cfg->steps[cfg->nsteps++] = st;
        } else if (strcasecmp(cmd, "KEY") == 0) {
            st.kind = STEP_KEY;
            st.ms = (n >= 3 && val >= 0) ? val : 25.0;
            char *tok = strtok(arg1, "+");
            while (tok && st.ncodes < MAX_COMBO_KEYS) {
                int c = parse_hotkey(tok);
                if (c > 0) st.codes[st.ncodes++] = c;
                tok = strtok(NULL, "+");
            }
            if (st.ncodes > 0) {
                cfg->steps[cfg->nsteps++] = st;
            }
        }
    }
    fclose(f);
    return cfg->nsteps;
}

static int setup_uinput_device(const config_t *cfg) {
    int fd = open("/dev/uinput", O_WRONLY | O_NONBLOCK);
    if (fd < 0) {
        perror("Failed to open /dev/uinput");
        return -1;
    }

    if (ioctl(fd, UI_SET_EVBIT, EV_KEY) < 0 ||
        ioctl(fd, UI_SET_EVBIT, EV_SYN) < 0) {
        perror("uinput base ioctl failed");
        close(fd);
        return -1;
    }

    struct uinput_setup usetup;
    memset(&usetup, 0, sizeof(usetup));
    usetup.id.bustype = BUS_USB;
    usetup.id.vendor = 0x1234;
    usetup.id.version = 1;

    bool need_kbd = cfg->is_keyboard || (cfg->script_path != NULL);
    bool need_mouse = (!cfg->is_keyboard) || (cfg->script_path != NULL);

    if (need_kbd) {
        for (int k = KEY_ESC; k <= KEY_F12; k++) {
            ioctl(fd, UI_SET_KEYBIT, k);
        }
        // Extra common keys (arrows, home/end/ins/del/rctrl/ralt/super)
        int extras[] = {
            KEY_RIGHTCTRL, KEY_RIGHTALT, KEY_LEFTMETA, KEY_RIGHTMETA,
            KEY_HOME, KEY_UP, KEY_PAGEUP, KEY_LEFT, KEY_RIGHT,
            KEY_END, KEY_DOWN, KEY_PAGEDOWN, KEY_INSERT, KEY_DELETE, KEY_PAUSE
        };
        for (size_t i = 0; i < sizeof(extras) / sizeof(extras[0]); i++) {
            ioctl(fd, UI_SET_KEYBIT, extras[i]);
        }
        if (cfg->is_keyboard && cfg->button > 0 && cfg->button < KEY_MAX) {
            ioctl(fd, UI_SET_KEYBIT, cfg->button);
        }
        for (int s = 0; s < cfg->nsteps; s++) {
            if (cfg->steps[s].kind == STEP_KEY) {
                for (int j = 0; j < cfg->steps[s].ncodes; j++) {
                    ioctl(fd, UI_SET_KEYBIT, cfg->steps[s].codes[j]);
                }
            }
        }
    }

    if (need_mouse) {
        ioctl(fd, UI_SET_KEYBIT, BTN_LEFT);
        ioctl(fd, UI_SET_KEYBIT, BTN_RIGHT);
        ioctl(fd, UI_SET_KEYBIT, BTN_MIDDLE);

        if (cfg->fixed_pos && cfg->script_path == NULL) {
            ioctl(fd, UI_SET_EVBIT, EV_ABS);
            ioctl(fd, UI_SET_ABSBIT, ABS_X);
            ioctl(fd, UI_SET_ABSBIT, ABS_Y);

            struct uinput_abs_setup abs_x = {0};
            abs_x.code = ABS_X;
            abs_x.absinfo.minimum = 0;
            abs_x.absinfo.maximum = (cfg->screen_w > 1) ? (cfg->screen_w - 1) : 1919;

            struct uinput_abs_setup abs_y = {0};
            abs_y.code = ABS_Y;
            abs_y.absinfo.minimum = 0;
            abs_y.absinfo.maximum = (cfg->screen_h > 1) ? (cfg->screen_h - 1) : 1079;

            ioctl(fd, UI_ABS_SETUP, &abs_x);
            ioctl(fd, UI_ABS_SETUP, &abs_y);
        } else {
            ioctl(fd, UI_SET_EVBIT, EV_REL);
            ioctl(fd, UI_SET_RELBIT, REL_X);
            ioctl(fd, UI_SET_RELBIT, REL_Y);
            ioctl(fd, UI_SET_RELBIT, REL_WHEEL);
            ioctl(fd, UI_SET_RELBIT, REL_WHEEL_HI_RES);
        }
    }

    if (cfg->script_path != NULL) {
        usetup.id.product = 0x567B;
        snprintf(usetup.name, UINPUT_MAX_NAME_SIZE, "%s", VIRTUAL_COMBO_NAME);
    } else if (cfg->is_keyboard) {
        usetup.id.product = 0x567A;
        snprintf(usetup.name, UINPUT_MAX_NAME_SIZE, "%s", VIRTUAL_KBD_NAME);
    } else {
        usetup.id.product = cfg->fixed_pos ? 0x5679 : 0x5678;
        snprintf(usetup.name, UINPUT_MAX_NAME_SIZE, "%s", VIRTUAL_MOUSE_NAME);
    }

    if (ioctl(fd, UI_DEV_SETUP, &usetup) < 0 ||
        ioctl(fd, UI_DEV_CREATE) < 0) {
        perror("UI_DEV_CREATE failed");
        close(fd);
        return -1;
    }

    usleep(200000);
    return fd;
}

static inline void emit_abs_pos(int fd, int x, int y) {
    struct input_event ev[3];
    memset(ev, 0, sizeof(ev));
    ev[0].type = EV_ABS; ev[0].code = ABS_X; ev[0].value = x;
    ev[1].type = EV_ABS; ev[1].code = ABS_Y; ev[1].value = y;
    ev[2].type = EV_SYN; ev[2].code = SYN_REPORT; ev[2].value = 0;
    ssize_t wr = write(fd, ev, sizeof(ev));
    (void)wr;
}

static inline void emit_scroll(int fd, int dir) {
    struct input_event ev[3];
    memset(ev, 0, sizeof(ev));
    ev[0].type = EV_REL; ev[0].code = REL_WHEEL; ev[0].value = dir;
    ev[1].type = EV_REL; ev[1].code = REL_WHEEL_HI_RES; ev[1].value = dir * 120;
    ev[2].type = EV_SYN; ev[2].code = SYN_REPORT; ev[2].value = 0;
    ssize_t wr = write(fd, ev, sizeof(ev));
    (void)wr;
}

static inline void emit_key_event(int fd, int code, int value) {
    if (code == BTN_SCROLL_UP) {
        if (value == 1) emit_scroll(fd, 1);
        return;
    }
    if (code == BTN_SCROLL_DOWN) {
        if (value == 1) emit_scroll(fd, -1);
        return;
    }
    struct input_event ev[2];
    memset(ev, 0, sizeof(ev));
    ev[0].type = EV_KEY; ev[0].code = (uint16_t)code; ev[0].value = value;
    ev[1].type = EV_SYN; ev[1].code = SYN_REPORT; ev[1].value = 0;
    ssize_t wr = write(fd, ev, sizeof(ev));
    (void)wr;
}

static void emit_mod_mask(int fd, int mask, int value) {
    if (mask & MOD_CTRL)  emit_key_event(fd, KEY_LEFTCTRL, value);
    if (mask & MOD_ALT)   emit_key_event(fd, KEY_LEFTALT, value);
    if (mask & MOD_SHIFT) emit_key_event(fd, KEY_LEFTSHIFT, value);
    if (mask & MOD_SUPER) emit_key_event(fd, KEY_LEFTMETA, value);
}

static bool hypr_ipc_cmd(const char *cmd, char *resp, size_t resp_sz) {
    const char *sig = getenv("HYPRLAND_INSTANCE_SIGNATURE");
    const char *xdg = getenv("XDG_RUNTIME_DIR");
    if (!sig || !xdg) return false;

    int s = socket(AF_UNIX, SOCK_STREAM, 0);
    if (s < 0) return false;

    struct sockaddr_un addr;
    memset(&addr, 0, sizeof(addr));
    addr.sun_family = AF_UNIX;
    snprintf(addr.sun_path, sizeof(addr.sun_path), "%s/hypr/%s/.socket.sock", xdg, sig);

    if (connect(s, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        close(s);
        return false;
    }

    size_t len = strlen(cmd);
    ssize_t w = write(s, cmd, len);
    if (w < 0) {
        close(s);
        return false;
    }

    if (resp && resp_sz > 1) {
        size_t total = 0;
        ssize_t n;
        while (total + 1 < resp_sz && (n = read(s, resp + total, resp_sz - 1 - total)) > 0) {
            total += (size_t)n;
        }
        resp[total] = '\0';
    }
    close(s);
    return true;
}

static bool hypr_get_active_window(char *out_win, size_t sz) {
    char buf[4096];
    if (!hypr_ipc_cmd("j/activewindow", buf, sizeof(buf))) return false;
    const char *p = strstr(buf, "\"address\"");
    if (!p) return false;
    p = strstr(p, "0x");
    if (!p) return false;
    char hex[64] = {0};
    size_t i = 0;
    while (p[i] && p[i] != '"' && i + 1 < sizeof(hex)) {
        hex[i] = p[i];
        i++;
    }
    if (i < 3) return false;
    snprintf(out_win, sz, "address:%s", hex);
    return true;
}

static void hypr_mod_str(int mod_mask, char *out, size_t sz) {
    out[0] = '\0';
    if (mod_mask & MOD_CTRL)  strncat(out, "CTRL ", sz - strlen(out) - 1);
    if (mod_mask & MOD_ALT)   strncat(out, "ALT ", sz - strlen(out) - 1);
    if (mod_mask & MOD_SHIFT) strncat(out, "SHIFT ", sz - strlen(out) - 1);
    if (mod_mask & MOD_SUPER) strncat(out, "SUPER ", sz - strlen(out) - 1);
    size_t n = strlen(out);
    if (n > 0 && out[n - 1] == ' ') out[n - 1] = '\0';
}

static void hypr_send_key(const char *win, int mod_mask, int evdev_code, const char *state) {
    if (!win || !win[0] || evdev_code <= 0) return;
    char mods[64];
    hypr_mod_str(mod_mask, mods, sizeof(mods));
    char cmd[512];
    snprintf(cmd, sizeof(cmd),
             "eval hl.dispatch(hl.dsp.send_key_state({mods=\"%s\",key=\"code:%d\",state=\"%s\",window=\"%s\"}))",
             mods, evdev_code + 8, state, win);
    char resp[128];
    hypr_ipc_cmd(cmd, resp, sizeof(resp));
}

static int test_bit(const unsigned long *bits, int bit) {
    return (bits[bit / (sizeof(unsigned long) * 8)] >> (bit % (sizeof(unsigned long) * 8))) & 1;
}

static int open_evdev_devices(int *fds, int max_fds, int target_key, int mod_mask) {
    DIR *dir = opendir("/dev/input");
    if (!dir) return 0;

    int count = 0;
    struct dirent *ent;
    while ((ent = readdir(dir)) != NULL && count < max_fds) {
        if (strncmp(ent->d_name, "event", 5) != 0) continue;

        char path[280];
        snprintf(path, sizeof(path), "/dev/input/%s", ent->d_name);

        int fd = open(path, O_RDONLY | O_NONBLOCK);
        if (fd < 0) continue;

        char name[256] = {0};
        ioctl(fd, EVIOCGNAME(sizeof(name)), name);
        if (strcmp(name, VIRTUAL_MOUSE_NAME) == 0 ||
            strcmp(name, VIRTUAL_KBD_NAME) == 0 ||
            strcmp(name, VIRTUAL_COMBO_NAME) == 0) {
            close(fd);
            continue;
        }

        unsigned long ev_bits[(EV_MAX + sizeof(unsigned long) * 8) / (sizeof(unsigned long) * 8)] = {0};
        unsigned long key_bits[(KEY_MAX + sizeof(unsigned long) * 8) / (sizeof(unsigned long) * 8)] = {0};

        if (ioctl(fd, EVIOCGBIT(0, sizeof(ev_bits)), ev_bits) >= 0 &&
            test_bit(ev_bits, EV_KEY) &&
            ioctl(fd, EVIOCGBIT(EV_KEY, sizeof(key_bits)), key_bits) >= 0) {
            bool match = test_bit(key_bits, target_key);
            if (!match && mod_mask != 0) {
                if ((mod_mask & MOD_CTRL) && (test_bit(key_bits, KEY_LEFTCTRL) || test_bit(key_bits, KEY_RIGHTCTRL))) match = true;
                if ((mod_mask & MOD_ALT) && (test_bit(key_bits, KEY_LEFTALT) || test_bit(key_bits, KEY_RIGHTALT))) match = true;
                if ((mod_mask & MOD_SHIFT) && (test_bit(key_bits, KEY_LEFTSHIFT) || test_bit(key_bits, KEY_RIGHTSHIFT))) match = true;
                if ((mod_mask & MOD_SUPER) && (test_bit(key_bits, KEY_LEFTMETA) || test_bit(key_bits, KEY_RIGHTMETA))) match = true;
            }
            if (match) {
                fds[count++] = fd;
                continue;
            }
        }
        close(fd);
    }

    closedir(dir);
    return count;
}

static int keycode_to_mod(uint16_t code) {
    switch (code) {
        case KEY_LEFTCTRL:
        case KEY_RIGHTCTRL:  return MOD_CTRL;
        case KEY_LEFTALT:
        case KEY_RIGHTALT:   return MOD_ALT;
        case KEY_LEFTSHIFT:
        case KEY_RIGHTSHIFT: return MOD_SHIFT;
        case KEY_LEFTMETA:
        case KEY_RIGHTMETA:  return MOD_SUPER;
        default:             return 0;
    }
}

typedef struct {
    const config_t *cfg;
} listener_args_t;

static void *hotkey_listener_thread(void *arg) {
    listener_args_t *largs = (listener_args_t *)arg;
    const config_t *cfg = largs->cfg;

    int fds[MAX_EVDEV_FDS];
    int nfds = open_evdev_devices(fds, MAX_EVDEV_FDS, cfg->hotkey, cfg->mod_mask);
    if (nfds == 0) return NULL;

    struct pollfd pfds[MAX_EVDEV_FDS];
    for (int i = 0; i < nfds; i++) {
        pfds[i].fd = fds[i];
        pfds[i].events = POLLIN;
    }

    int held_mods = 0;

    while (atomic_load(&g_running)) {
        int ret = poll(pfds, (nfds_t)nfds, 25);
        if (ret <= 0) continue;

        for (int i = 0; i < nfds; i++) {
            if (!(pfds[i].revents & POLLIN)) continue;

            struct input_event ev;
            while (read(pfds[i].fd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) {
                if (ev.type != EV_KEY) continue;

                int m = keycode_to_mod(ev.code);
                if (m != 0) {
                    if (ev.value == 1 || ev.value == 2) held_mods |= m;
                    else if (ev.value == 0) held_mods &= ~m;
                }

                if (ev.code == (uint16_t)cfg->hotkey) {
                    bool mods_ok = (cfg->mod_mask == 0) || ((held_mods & cfg->mod_mask) == cfg->mod_mask);
                    if (cfg->mode == MODE_TOGGLE) {
                        if (ev.value == 1 && mods_ok) {
                            bool prev = atomic_load(&g_clicking);
                            atomic_store(&g_clicking, !prev);
                        }
                    } else {
                        if (ev.value == 1 && mods_ok) atomic_store(&g_clicking, true);
                        else if (ev.value == 0) atomic_store(&g_clicking, false);
                    }
                }
            }
        }
    }

    for (int i = 0; i < nfds; i++) close(fds[i]);
    return NULL;
}

static inline void ts_add_ns(struct timespec *ts, int64_t ns) {
    ts->tv_nsec += ns;
    while (ts->tv_nsec >= 1000000000L) {
        ts->tv_nsec -= 1000000000L;
        ts->tv_sec += 1;
    }
    while (ts->tv_nsec < 0) {
        ts->tv_nsec += 1000000000L;
        ts->tv_sec -= 1;
    }
}

static inline double ts_diff_sec(const struct timespec *a, const struct timespec *b) {
    return (double)(a->tv_sec - b->tv_sec) + (double)(a->tv_nsec - b->tv_nsec) / 1e9;
}

// Interruptible sleep in ms (checks g_clicking & g_running every 15ms)
static bool sleep_interruptible_ms(double ms) {
    if (ms <= 0.0) return atomic_load(&g_clicking) && atomic_load(&g_running);
    struct timespec start, now;
    clock_gettime(CLOCK_MONOTONIC, &start);
    double target_sec = ms / 1000.0;
    while (atomic_load(&g_clicking) && atomic_load(&g_running)) {
        clock_gettime(CLOCK_MONOTONIC, &now);
        double rem = target_sec - ts_diff_sec(&now, &start);
        if (rem <= 0.0) return true;
        useconds_t chunk = (rem > 0.015) ? 15000 : (useconds_t)(rem * 1e6);
        if (chunk > 0) usleep(chunk);
    }
    return false;
}

static uint64_t xorshift64(uint64_t *state) {
    uint64_t x = *state;
    x ^= x << 13; x ^= x >> 7; x ^= x << 17;
    *state = x;
    return x;
}

int main(int argc, char **argv) {
    config_t cfg;
    memset(&cfg, 0, sizeof(cfg));
    cfg.cps = 100.0;
    cfg.interval_ms = 10.0;
    cfg.button = BTN_LEFT;
    cfg.hotkey = KEY_F6;
    cfg.mode = MODE_TOGGLE;
    cfg.hold_us = -1;
    cfg.screen_w = 1920;
    cfg.screen_h = 1080;

    for (int i = 1; i < argc; i++) {
        if ((strcmp(argv[i], "-c") == 0 || strcmp(argv[i], "--cps") == 0) && i + 1 < argc) {
            cfg.cps = atof(argv[++i]);
            if (cfg.cps < 0) cfg.cps = 0;
            cfg.use_interval_ms = false;
        } else if ((strcmp(argv[i], "-i") == 0 || strcmp(argv[i], "--interval-ms") == 0) && i + 1 < argc) {
            cfg.interval_ms = atof(argv[++i]);
            if (cfg.interval_ms < 0) cfg.interval_ms = 0;
            cfg.use_interval_ms = true;
        } else if (strcmp(argv[i], "--jitter-ms") == 0 && i + 1 < argc) {
            cfg.jitter_ms = atof(argv[++i]);
            if (cfg.jitter_ms < 0) cfg.jitter_ms = 0;
        } else if ((strcmp(argv[i], "-d") == 0 || strcmp(argv[i], "--duration") == 0) && i + 1 < argc) {
            cfg.duration_sec = atof(argv[++i]);
            if (cfg.duration_sec < 0) cfg.duration_sec = 0;
        } else if ((strcmp(argv[i], "-b") == 0 || strcmp(argv[i], "--button") == 0) && i + 1 < argc) {
            cfg.button = parse_button(argv[++i]);
            cfg.is_keyboard = false;
            if (cfg.button < 0) return 1;
        } else if (strcmp(argv[i], "--target-key") == 0 && i + 1 < argc) {
            cfg.button = parse_hotkey(argv[++i]);
            cfg.is_keyboard = true;
            cfg.fixed_pos = false;
            if (cfg.button < 0) return 1;
        } else if (strcmp(argv[i], "--target-mod") == 0 && i + 1 < argc) {
            cfg.target_mod = atoi(argv[++i]);
        } else if (strcmp(argv[i], "--script") == 0 && i + 1 < argc) {
            cfg.script_path = argv[++i];
        } else if (strcmp(argv[i], "--target-window") == 0 && i + 1 < argc) {
            cfg.target_window = argv[++i];
        } else if (strcmp(argv[i], "--double") == 0) {
            cfg.double_click = true;
        } else if (strcmp(argv[i], "--hold-press") == 0) {
            cfg.hold_press = true;
        } else if (strcmp(argv[i], "--hold-ms") == 0 && i + 1 < argc) {
            double hms = atof(argv[++i]);
            if (hms >= 0) cfg.hold_us = (long)(hms * 1000.0);
        } else if (strcmp(argv[i], "--hold-us") == 0 && i + 1 < argc) {
            cfg.hold_us = atol(argv[++i]);
        } else if ((strcmp(argv[i], "-k") == 0 || strcmp(argv[i], "--hotkey") == 0) && i + 1 < argc) {
            cfg.hotkey = parse_hotkey(argv[++i]);
            if (cfg.hotkey < 0) return 1;
        } else if (strcmp(argv[i], "--mod") == 0 && i + 1 < argc) {
            cfg.mod_mask = atoi(argv[++i]);
        } else if ((strcmp(argv[i], "-m") == 0 || strcmp(argv[i], "--mode") == 0) && i + 1 < argc) {
            const char *m = argv[++i];
            if (strcasecmp(m, "toggle") == 0) cfg.mode = MODE_TOGGLE;
            else if (strcasecmp(m, "hold") == 0) cfg.mode = MODE_HOLD;
            else return 1;
        } else if ((strcmp(argv[i], "-n") == 0 || strcmp(argv[i], "--count") == 0) && i + 1 < argc) {
            cfg.max_clicks = atol(argv[++i]);
        } else if (strcmp(argv[i], "--pos") == 0 && i + 1 < argc) {
            if (sscanf(argv[++i], "%d,%d", &cfg.pos_x, &cfg.pos_y) != 2) return 1;
            cfg.fixed_pos = true;
        } else if (strcmp(argv[i], "--screen") == 0 && i + 1 < argc) {
            if (sscanf(argv[++i], "%d,%d", &cfg.screen_w, &cfg.screen_h) != 2) return 1;
        } else if (strcmp(argv[i], "--start-now") == 0) {
            cfg.start_active = true;
        } else if (strcmp(argv[i], "--delay-ms") == 0 && i + 1 < argc) {
            cfg.start_delay_ms = atol(argv[++i]);
        } else if (strcmp(argv[i], "--status-lines") == 0) {
            cfg.status_lines = true;
        } else if (strcmp(argv[i], "-q") == 0 || strcmp(argv[i], "--quiet") == 0) {
            cfg.quiet = true;
        }
    }

    if (cfg.script_path != NULL) {
        if (load_script(&cfg, cfg.script_path) <= 0) {
            fprintf(stderr, "Script is empty or unreadable: %s\n", cfg.script_path);
            return 1;
        }
    }

    signal(SIGINT, handle_signal);
    signal(SIGTERM, handle_signal);

    int ufd = setup_uinput_device(&cfg);
    if (ufd < 0) return 1;

    listener_args_t largs = { .cfg = &cfg };
    pthread_t listener_tid;
    if (pthread_create(&listener_tid, NULL, hotkey_listener_thread, &largs) != 0) {
        ioctl(ufd, UI_DEV_DESTROY);
        close(ufd);
        return 1;
    }

    int64_t period_ns = 0;
    if (cfg.use_interval_ms) {
        period_ns = (cfg.interval_ms > 0.0) ? (int64_t)(cfg.interval_ms * 1000000.0) : 500000L;
    } else {
        period_ns = (cfg.cps > 0.0) ? (int64_t)(1000000000.0 / cfg.cps) : 500000L;
    }

    int64_t hold_ns = 0;
    if (cfg.hold_us >= 0) {
        hold_ns = (int64_t)cfg.hold_us * 1000;
    } else if (period_ns > 0) {
        hold_ns = period_ns / 4;
        if (hold_ns > 2000000L) hold_ns = 2000000L;
        if (hold_ns < 50000L) hold_ns = period_ns / 2;
    } else {
        hold_ns = 20000L;
    }

    if (cfg.status_lines) {
        printf("STATUS READY\n");
        fflush(stdout);
    }

    if (cfg.start_active) {
        if (cfg.start_delay_ms > 0) usleep((useconds_t)(cfg.start_delay_ms * 1000));
        atomic_store(&g_clicking, true);
    }

    struct timespec next_click = {0, 0}, session_start = {0, 0}, last_report = {0, 0}, last_abs = {0, 0}, last_keepalive = {0, 0};
    bool was_clicking = false;
    uint64_t session_clicks = 0;
    uint64_t rng_state = (uint64_t)time(NULL) ^ (uint64_t)getpid() ^ 0x9e3779b97f4a7c15ULL;
    char resolved_win[128] = {0};

    while (atomic_load(&g_running)) {
        if (!atomic_load(&g_clicking)) {
            if (was_clicking) {
                if (cfg.script_path == NULL) {
                    if (resolved_win[0]) {
                        hypr_send_key(resolved_win, cfg.target_mod, cfg.button, "up");
                    } else {
                        emit_key_event(ufd, cfg.button, 0);
                        if (cfg.target_mod) emit_mod_mask(ufd, cfg.target_mod, 0);
                    }
                }
                was_clicking = false;
                if (cfg.status_lines) {
                    struct timespec now;
                    clock_gettime(CLOCK_MONOTONIC, &now);
                    printf("STATS %lu %.2f\nSTATUS PAUSED\n",
                           (unsigned long)atomic_load(&g_total_clicks),
                           ts_diff_sec(&now, &session_start));
                    fflush(stdout);
                }
            }
            usleep(5000);
            continue;
        }

        if (!was_clicking) {
            clock_gettime(CLOCK_MONOTONIC, &next_click);
            session_start = next_click;
            last_report = next_click;
            last_abs = next_click;
            last_keepalive = next_click;
            session_clicks = 0;
            was_clicking = true;
            resolved_win[0] = '\0';
            if (cfg.target_window && cfg.target_window[0]) {
                if (strcasecmp(cfg.target_window, "auto") == 0) {
                    hypr_get_active_window(resolved_win, sizeof(resolved_win));
                } else {
                    snprintf(resolved_win, sizeof(resolved_win), "%s", cfg.target_window);
                }
            }
            if (cfg.fixed_pos && cfg.script_path == NULL) {
                emit_abs_pos(ufd, cfg.pos_x, cfg.pos_y);
            }
            if (cfg.hold_press && cfg.script_path == NULL) {
                if (resolved_win[0]) {
                    hypr_send_key(resolved_win, cfg.target_mod, cfg.button, "down");
                } else {
                    if (cfg.target_mod) emit_mod_mask(ufd, cfg.target_mod, 1);
                    emit_key_event(ufd, cfg.button, 1);
                }
                session_clicks = 1;
                atomic_fetch_add(&g_total_clicks, 1);
            }
            if (cfg.status_lines) {
                printf("STATUS ACTIVE\n");
                fflush(stdout);
            }
        }

        // --- MODE 1: SCRIPT / MACRO ---
        if (cfg.script_path != NULL) {
            for (int s = 0; s < cfg.nsteps && atomic_load(&g_clicking) && atomic_load(&g_running); s++) {
                const script_step_t *st = &cfg.steps[s];
                if (st->kind == STEP_WAIT) {
                    sleep_interruptible_ms(st->ms);
                } else if (st->kind == STEP_MOUSE) {
                    emit_key_event(ufd, st->codes[0], 1);
                    if (st->codes[0] != BTN_SCROLL_UP && st->codes[0] != BTN_SCROLL_DOWN) {
                        sleep_interruptible_ms(st->ms);
                        emit_key_event(ufd, st->codes[0], 0);
                    }
                } else if (st->kind == STEP_KEY) {
                    if (resolved_win[0]) {
                        int m = 0, main_code = st->codes[st->ncodes - 1];
                        for (int j = 0; j < st->ncodes - 1; j++) m |= keycode_to_mod((uint16_t)st->codes[j]);
                        hypr_send_key(resolved_win, m, main_code, "down");
                        sleep_interruptible_ms(st->ms);
                        hypr_send_key(resolved_win, m, main_code, "up");
                    } else {
                        for (int j = 0; j < st->ncodes; j++) emit_key_event(ufd, st->codes[j], 1);
                        sleep_interruptible_ms(st->ms);
                        for (int j = st->ncodes - 1; j >= 0; j--) emit_key_event(ufd, st->codes[j], 0);
                    }
                }
                struct timespec now;
                clock_gettime(CLOCK_MONOTONIC, &now);
                double elapsed = ts_diff_sec(&now, &session_start);
                if (cfg.status_lines && ts_diff_sec(&now, &last_report) >= 0.1) {
                    printf("STATS %lu %.2f\n", (unsigned long)atomic_load(&g_total_clicks), elapsed);
                    fflush(stdout);
                    last_report = now;
                }
                if (cfg.duration_sec > 0.0 && elapsed >= cfg.duration_sec) {
                    atomic_store(&g_clicking, false);
                    break;
                }
            }
            session_clicks++;
            atomic_fetch_add(&g_total_clicks, 1);

            struct timespec now;
            clock_gettime(CLOCK_MONOTONIC, &now);
            double elapsed = ts_diff_sec(&now, &session_start);
            if (cfg.status_lines) {
                printf("STATS %lu %.2f\n", (unsigned long)atomic_load(&g_total_clicks), elapsed);
                fflush(stdout);
                last_report = now;
            }
            if ((cfg.max_clicks > 0 && (long)session_clicks >= cfg.max_clicks) ||
                (cfg.duration_sec > 0.0 && elapsed >= cfg.duration_sec)) {
                atomic_store(&g_clicking, false);
                continue;
            }
            if (cfg.interval_ms > 0.0) {
                sleep_interruptible_ms(cfg.interval_ms);
            }
            continue;
        }

        // --- MODE 2: CONTINUOUS HOLD ---
        if (cfg.hold_press) {
            usleep(10000);
            struct timespec now;
            clock_gettime(CLOCK_MONOTONIC, &now);
            double elapsed = ts_diff_sec(&now, &session_start);
            if (resolved_win[0] && ts_diff_sec(&now, &last_keepalive) >= 0.35) {
                hypr_send_key(resolved_win, cfg.target_mod, cfg.button, "repeat");
                last_keepalive = now;
            }
            if (cfg.status_lines && ts_diff_sec(&now, &last_report) >= 0.1) {
                printf("STATS %lu %.2f\n", (unsigned long)atomic_load(&g_total_clicks), elapsed);
                fflush(stdout);
                last_report = now;
            }
            if (cfg.duration_sec > 0.0 && elapsed >= cfg.duration_sec) {
                atomic_store(&g_clicking, false);
            }
            continue;
        }

        // --- MODE 3: STANDARD CLICK / KEY PRESS / SCROLL ---
        int reps = cfg.double_click ? 2 : 1;
        for (int r = 0; r < reps; r++) {
            if (resolved_win[0] && cfg.is_keyboard) {
                hypr_send_key(resolved_win, cfg.target_mod, cfg.button, "down");
                if (hold_ns > 0) {
                    if (hold_ns > 15000000L) sleep_interruptible_ms((double)hold_ns / 1e6);
                    else {
                        struct timespec rel;
                        clock_gettime(CLOCK_MONOTONIC, &rel);
                        ts_add_ns(&rel, hold_ns);
                        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &rel, NULL);
                    }
                }
                hypr_send_key(resolved_win, cfg.target_mod, cfg.button, "up");
            } else {
                if (cfg.target_mod) emit_mod_mask(ufd, cfg.target_mod, 1);
                emit_key_event(ufd, cfg.button, 1);
                if (cfg.button != BTN_SCROLL_UP && cfg.button != BTN_SCROLL_DOWN && hold_ns > 0) {
                    if (hold_ns > 15000000L) {
                        sleep_interruptible_ms((double)hold_ns / 1e6);
                    } else {
                        struct timespec rel;
                        clock_gettime(CLOCK_MONOTONIC, &rel);
                        ts_add_ns(&rel, hold_ns);
                        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &rel, NULL);
                    }
                }
                emit_key_event(ufd, cfg.button, 0);
                if (cfg.target_mod) emit_mod_mask(ufd, cfg.target_mod, 0);
            }

            session_clicks++;
            atomic_fetch_add(&g_total_clicks, 1);

            if (r == 0 && reps == 2) {
                struct timespec gap = {0, 15000000};
                nanosleep(&gap, NULL);
            }
        }

        struct timespec now;
        clock_gettime(CLOCK_MONOTONIC, &now);
        double elapsed = ts_diff_sec(&now, &session_start);

        if (cfg.fixed_pos && ts_diff_sec(&now, &last_abs) >= 0.1) {
            emit_abs_pos(ufd, cfg.pos_x, cfg.pos_y);
            last_abs = now;
        }
        if (cfg.status_lines && ts_diff_sec(&now, &last_report) >= 0.1) {
            printf("STATS %lu %.2f\n", (unsigned long)atomic_load(&g_total_clicks), elapsed);
            fflush(stdout);
            last_report = now;
        }

        if ((cfg.max_clicks > 0 && (long)session_clicks >= cfg.max_clicks) ||
            (cfg.duration_sec > 0.0 && elapsed >= cfg.duration_sec)) {
            atomic_store(&g_clicking, false);
            if (cfg.start_active && !cfg.status_lines) {
                atomic_store(&g_running, false);
                break;
            }
            continue;
        }

        if (period_ns > 0) {
            int64_t step_ns = period_ns;
            if (cfg.jitter_ms > 0.0) {
                double u = ((double)(xorshift64(&rng_state) & 0xFFFFFF) / (double)0xFFFFFF) * 2.0 - 1.0;
                step_ns += (int64_t)(u * cfg.jitter_ms * 1000000.0);
                if (step_ns < hold_ns + 50000L) step_ns = hold_ns + 50000L;
            }
            if (step_ns > 50000000L) {
                // For intervals > 50ms use interruptible sleep so hotkey stops immediately
                sleep_interruptible_ms((double)step_ns / 1e6);
                clock_gettime(CLOCK_MONOTONIC, &next_click);
            } else {
                ts_add_ns(&next_click, step_ns);
                clock_gettime(CLOCK_MONOTONIC, &now);
                if (now.tv_sec > next_click.tv_sec ||
                    (now.tv_sec == next_click.tv_sec && now.tv_nsec > next_click.tv_nsec + period_ns)) {
                    next_click = now;
                } else {
                    clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next_click, NULL);
                }
            }
        }
    }

    if (cfg.script_path == NULL) {
        if (resolved_win[0]) {
            hypr_send_key(resolved_win, cfg.target_mod, cfg.button, "up");
        } else {
            emit_key_event(ufd, cfg.button, 0);
            if (cfg.target_mod) emit_mod_mask(ufd, cfg.target_mod, 0);
        }
    }
    pthread_join(listener_tid, NULL);

    ioctl(ufd, UI_DEV_DESTROY);
    close(ufd);

    if (cfg.status_lines) {
        printf("STATUS STOPPED\n");
        fflush(stdout);
    }
    return 0;
}

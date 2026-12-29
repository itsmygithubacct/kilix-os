/*
 * flames.c - the flames of hell, as a terminal screensaver.
 *
 * Every character cell shows two square pixels (an upper half block), so the
 * picture is C x 2R pixels. Heat rises from the bottom row, cools unevenly on
 * the way and is coloured by a short palette. Now and then the fire takes the
 * shape of the Kilix fire kitten, or of its name, and bursts.
 *
 * Only cells that changed are sent, in one write and one synchronized update a
 * frame, like matrix.c. No libraries, not even libm.
 *
 * Build: cc -O2 -o flames flames.c
 * Run:   ./flames            any key ends it; the size may change at any time
 *        ./flames --seed N --frames N    the same picture each time, for tests
 */
#define _DEFAULT_SOURCE
#include <errno.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

#include "flames-kitten.h"      /* KIT_W, KIT_H, KITTEN[]: made by art/render.py */

#define FPS       24
#define LEVELS    28            /* steps of the palette */
#define SPARKS    700
#define MAX_CELLS 1000000       /* far past any screen; keeps the sums in range */

/* black, dried blood, red, orange, yellow, white: heat 0 to 1 */
static const struct { float at; int r, g, b; } STOPS[] = {
    {0.00f, 3, 0, 2},     {0.12f, 38, 3, 6},     {0.28f, 112, 9, 6},   {0.46f, 196, 36, 6},
    {0.64f, 240, 104, 10}, {0.82f, 255, 192, 42}, {1.00f, 255, 249, 204},
};

static const char *const WORD[] = {     /* the other shape */
    "X...X.XXX.X.....XXX.X...X",
    "X..X...X..X......X..X...X",
    "X.X....X..X......X...X.X.",
    "XX.....X..X......X....X..",
    "X.X....X..X......X...X.X.",
    "X..X...X..X......X..X...X",
    "X...X.XXX.XXXXX.XXX.X...X",
};
#define WORD_W 25
#define WORD_H 7

enum { WAIT, GATHER, FORM, HOLD, BURST };       /* what the shape is doing */
static const int LASTS[] = {0, FPS, FPS * 3 / 4, FPS * 5 / 2, FPS * 3 / 4};

static struct termios saved_tty;
static int have_tty;
static volatile sig_atomic_t stop, resized = 1;

static int W, H;                        /* the picture, in pixels */
static float *heat, *noise;             /* W x H, and W x 2H scrolling upwards */
static unsigned char *now, *was;        /* colour of each pixel, new and on screen */
static float *shape;                    /* heat of the shape; below 0 is outside */
static char *out;
static struct { float x, y, vx, vy, heat, fade; } spark[SPARKS];
static int state, frames_in, wait_for, bursts, next_spark;
static float mid_x, mid_y;              /* the middle of the shape */
static char ink[LEVELS][20];
static int ink_len[LEVELS];
static uint32_t seed = 1;

static void on_stop(int s) { (void)s; stop = 1; }
static void on_resize(int s) { (void)s; resized = 1; }

static uint32_t rnd(void) { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
static float chance(void) { return (float)(rnd() >> 8) / 16777216.0f; }
static float between(float a, float b) { return a + (b - a) * chance(); }
static float clamp(float v, float a, float b) { return v < a ? a : v > b ? b : v; }

static void send(const char *p, size_t n) {
    while (n > 0) {
        ssize_t did = write(STDOUT_FILENO, p, n);
        if (did > 0) { p += did; n -= (size_t)did; }
        else if (stop || errno != EINTR) { stop = 1; return; }     /* the terminal has gone */
    }
}
static void say(const char *text) { send(text, strlen(text)); }

static void restore(void) {
    static const char end[] = "\x1b[?2026l\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l";
    (void)!write(STDOUT_FILENO, end, sizeof end - 1);
    if (have_tty) tcsetattr(STDIN_FILENO, TCSAFLUSH, &saved_tty);   /* drop unread keys */
}

static void make_palette(void) {
    for (int i = 0; i < LEVELS; i++) {
        float v = (float)i / (LEVELS - 1);
        int s = 0;
        while (v > STOPS[s + 1].at) s++;
        float t = (v - STOPS[s].at) / (STOPS[s + 1].at - STOPS[s].at);
        ink_len[i] = snprintf(ink[i], sizeof ink[i], "8;2;%d;%d;%dm",
            STOPS[s].r + (int)(t * (float)(STOPS[s + 1].r - STOPS[s].r)),
            STOPS[s].g + (int)(t * (float)(STOPS[s + 1].g - STOPS[s].g)),
            STOPS[s].b + (int)(t * (float)(STOPS[s + 1].b - STOPS[s].b)));
    }
}

/* Random dots blurred into blobs taller than wide, stretched to 0..1. */
static void make_noise(void) {
    int rows = 2 * H, n = W * rows, r = H / 30 + 1, tall = 4 * r;
    float *t = malloc((size_t)n * sizeof *t), lo = 1, hi = 0;
    if (!t) { stop = 1; return; }
    for (int i = 0; i < n; i++) noise[i] = chance();
    for (int pass = 0; pass < 2; pass++) {
        for (int y = 0; y < rows; y++) for (int x = 0; x < W; x++) {
            float sum = 0;
            for (int d = -r; d <= r; d++) sum += noise[y * W + ((x + d) % W + W) % W];
            t[y * W + x] = sum;
        }
        for (int y = 0; y < rows; y++) for (int x = 0; x < W; x++) {
            float sum = 0;
            for (int d = -tall; d <= tall; d++) sum += t[((y + d) % rows + rows) % rows * W + x];
            noise[y * W + x] = sum / (float)((2 * r + 1) * (2 * tall + 1));
        }
    }
    free(t);
    for (int i = 0; i < n; i++) { if (noise[i] < lo) lo = noise[i]; if (noise[i] > hi) hi = noise[i]; }
    for (int i = 0; i < n; i++) noise[i] = (noise[i] - lo) / (hi - lo + 1e-6f);
}

static void resize(void) {
    struct winsize ws;
    int rows = 24, cols = 80;
    if (ioctl(STDOUT_FILENO, TIOCGWINSZ, &ws) == 0 && ws.ws_row && ws.ws_col) {
        rows = ws.ws_row; cols = ws.ws_col;
    }
    if ((long)rows * cols > MAX_CELLS) { rows = 24; cols = 80; }
    size_t n = (size_t)rows * 2 * (size_t)cols;
    free(heat); free(noise); free(now); free(was); free(shape); free(out);
    W = cols; H = rows * 2;
    heat = calloc(n, sizeof *heat); noise = malloc(2 * n * sizeof *noise);
    shape = malloc(n * sizeof *shape); now = malloc(n); was = malloc(n);
    out = malloc(n / 2 * 64 + 64);      /* no cell needs more */
    if (!heat || !noise || !shape || !now || !was || !out) { stop = 1; return; }
    memset(was, 255, n);                /* no such colour: draw everything */
    memset(spark, 0, sizeof spark);
    state = WAIT; wait_for = FPS * 5; frames_in = 0;
    make_noise();
    say("\x1b[0m\x1b[2J");
}

static void add_spark(float x, float y, float vx, float vy, float hot, float fade) {
    int i = next_spark++ % SPARKS;
    spark[i].x = x; spark[i].y = y; spark[i].vx = vx; spark[i].vy = vy;
    spark[i].heat = hot; spark[i].fade = fade;
}

/* The heat of the kitten between two corners of its drawing: an average, or
 * outside when most of it is. */
static float kitten(float x0, float y0, float x1, float y1) {
    int ax = (int)x0, ay = (int)y0, bx = (int)x1, by = (int)y1, in = 0, all = 0, sum = 0;
    if (bx <= ax) bx = ax + 1;
    if (by <= ay) by = ay + 1;
    for (int y = ay; y < by && y < KIT_H; y++) for (int x = ax; x < bx && x < KIT_W; x++) {
        char c = KITTEN[y][x];
        all++;
        if (c != '.') { in++; sum += c <= '9' ? c - '0' : c - 'a' + 10; }
    }
    return in * 2 < all || !in ? -1.0f : (float)sum / (float)in / 15.0f;
}

/* Put the next shape somewhere above the flames. */
static int place_shape(void) {
    int word = bursts % 4 == 3, w, h;
    for (int i = 0; i < W * H; i++) shape[i] = -1;
    if (word) {
        int k = (int)clamp((float)W * 0.72f / WORD_W, 0, (float)H * 0.42f / WORD_H);
        if (k < 1) return 0;
        w = WORD_W * k; h = WORD_H * k;
    } else {
        h = (int)clamp((float)H * 0.66f, 0, (float)W * 0.8f * KIT_H / KIT_W);
        if (h < 22) return 0;           /* too small to be recognised */
        w = h * KIT_W / KIT_H;
    }
    int left = (int)(((float)(W - w)) * between(0.2f, 0.8f)), top = (int)((float)(H - h) * (word ? 0.3f : 0.28f));
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
        float v;
        if (word) v = WORD[y * WORD_H / h][x * WORD_W / w] == 'X' ? 0.95f - 0.35f * (float)y / (float)h : -1;
        else v = kitten((float)x * KIT_W / (float)w, (float)y * KIT_H / (float)h,
                        (float)(x + 1) * KIT_W / (float)w, (float)(y + 1) * KIT_H / (float)h);
        shape[(top + y) * W + left + x] = v;
    }
    return 1;
}

/* The shape flies apart: sparks go everywhere. */
static void burst(void) {
    int n = 0;
    mid_x = mid_y = 0;
    for (int i = 0; i < W * H; i++) if (shape[i] >= 0) { mid_x += (float)(i % W); mid_y += (float)(i / W); n++; }
    if (!n) return;
    mid_x /= (float)n; mid_y /= (float)n;
    for (int i = 0; i < W * H; i++) {
        if (shape[i] < 0 || rnd() % (uint32_t)n >= SPARKS * 3 / 4) continue;
        float x = (float)(i % W), y = (float)(i / W), push = between(0.04f, 0.13f);
        add_spark(x, y, (x - mid_x) * push + between(-0.4f, 0.4f),
                  (y - mid_y) * push - between(0.0f, 0.02f) * (float)H, between(0.8f, 1.2f), between(0.010f, 0.030f));
    }
}

static void advance_shape(void) {
    frames_in++;
    if (state == WAIT) {
        if (frames_in < wait_for) return;
        frames_in = 0;
        if (place_shape()) state = GATHER;
        else bursts++;
        return;
    }
    if (frames_in < LASTS[state]) return;
    frames_in = 0;
    if (state != BURST) { if (++state == BURST) burst(); return; }
    bursts++;
    state = WAIT;
    wait_for = (int)(between(12, 26) * FPS);
}

static void burn(int step) {
    static int scroll, wind;
    scroll = (scroll + 1) % (2 * H);
    if (rnd() % 40 == 0) wind = (int)(rnd() % 3) - 1;
    /* The fire swells while a shape gathers. */
        float reach = state == GATHER ? 1.5f : 1.1f;
    float cool = 1.0f / (reach * (float)H);
    for (int y = 0; y < H - 1; y++) {
        const float *below = heat + (y + 1) * W, *under = heat + (y + 2 < H ? y + 2 : y + 1) * W;
        const float *gap = noise + (y + scroll) % (2 * H) * W;
        for (int x = 0; x < W; x++) {
            uint32_t r = rnd();
            int from = x + (int)(r % 3) - 1;
            if (wind && (r >> 8) % 4 == 0) from -= wind;
            from = from < 0 ? 0 : from >= W ? W - 1 : from;
            int l = from ? from - 1 : 0, g = from < W - 1 ? from + 1 : W - 1;
            float v = (below[l] + below[g]) * 0.1f + (below[from] + under[from]) * 0.4f;
            float n = gap[x];
            v -= cool * (0.1f + 7 * n * n) + (float)((r >> 16) & 255) * cool * (1.0f / 255);
            heat[y * W + x] = v > 0 ? v : 0;
        }
    }
    const float *gap = noise + scroll * W;
    for (int x = 0; x < W; x++)
        heat[(H - 1) * W + x] = clamp(1.25f - 0.75f * gap[x] + between(-0.1f, 0.1f), 0, 1.2f);
    /* A shape burns too: flames rise from its upper edges. */
    if (state == FORM || state == HOLD)
        for (int i = W; i < W * H; i++)
            if (shape[i] >= 0 && shape[i - W] < 0 && (state == HOLD || i / W > H - H * frames_in / LASTS[FORM]))
                heat[i - W] = between(0.45f, 0.95f);
    if (step == 0 && rnd() % 3 == 0)
        add_spark(between(0, (float)W), (float)H * between(0.55f, 0.95f), between(-0.3f, 0.3f),
                  -between(0.008f, 0.02f) * (float)H, between(0.6f, 1.0f), between(0.008f, 0.02f));
}

static void paint(void) {
    for (int i = 0; i < W * H; i++) now[i] = (unsigned char)(clamp(heat[i], 0, 1) * (LEVELS - 1) + 0.5f);
    for (int i = 0; i < SPARKS; i++) {
        if (spark[i].heat <= 0) continue;
        spark[i].x += spark[i].vx + between(-0.25f, 0.25f);
        spark[i].y += spark[i].vy;
        spark[i].vx *= 0.96f;
        spark[i].vy = spark[i].vy * 0.96f - 0.0004f * (float)H;
        spark[i].heat -= spark[i].fade;
        if (spark[i].x < 0 || spark[i].y < 0 || spark[i].x >= (float)W || spark[i].y >= (float)H) { spark[i].heat = 0; continue; }
        unsigned char v = (unsigned char)(clamp(spark[i].heat, 0, 1) * (LEVELS - 1));
        unsigned char *at = now + (int)spark[i].y * W + (int)spark[i].x;
        if (v > *at) *at = v;
    }
    if (state == FORM || state == HOLD) {
        /* The shape itself, from its feet up. */
        float up = state == HOLD ? 2 : 1.3f * (float)frames_in / (float)LASTS[FORM];
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
            float v = shape[y * W + x];
            if (v < 0 || 1 - (float)y / (float)H + 0.3f * noise[y * W + x] > up) continue;
            v += v > 0.25f ? between(-0.05f, 0.05f) : 0;
            now[y * W + x] = (unsigned char)(clamp(v, 0, 1) * (LEVELS - 1) + 0.5f);
        }
    } else if (state == BURST) {
        /* It grows, brighter at first, and breaks up into the fire. */
        float t = (float)frames_in / (float)LASTS[BURST], back = 1 / (1 + 1.1f * t);
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
            int fx = (int)(mid_x + ((float)x - mid_x) * back + 0.5f), fy = (int)(mid_y + ((float)y - mid_y) * back + 0.5f);
            if (fx < 0 || fy < 0 || fx >= W || fy >= H) continue;
            float v = shape[fy * W + fx];
            if (v < 0 || 0.55f * chance() + 0.55f * noise[fy * W + fx] < t) continue;
            v = v * (1.45f - 0.6f * t) + (v > 0.25f ? 0.1f : 0);
            now[y * W + x] = (unsigned char)(clamp(v, 0, 1) * (LEVELS - 1) + 0.5f);
            if (v > heat[y * W + x]) heat[y * W + x] = v * 0.9f;
        }
    }
}

static void show(void) {
    char *p = out;
    int row = -1, col = -1, fg = -1, bg = -1;
    p += sprintf(p, "\x1b[?2026h");
    for (int y = 0; y < H; y += 2) for (int x = 0; x < W; x++) {
        unsigned char *a = now + y * W + x, *b = a + W;
        size_t i = (size_t)(a - now);
        if (*a == was[i] && *b == was[i + (size_t)W]) continue;
        was[i] = *a; was[i + (size_t)W] = *b;
        if (row != y || col != x) p += sprintf(p, "\x1b[%d;%dH", y / 2 + 1, x + 1);
        row = y; col = x + 1;
        if (bg != *b) { bg = *b; memcpy(p, "\x1b[4", 3); memcpy(p + 3, ink[bg], (size_t)ink_len[bg]); p += 3 + ink_len[bg]; }
        if (*a == *b) { *p++ = ' '; continue; }
        if (fg != *a) { fg = *a; memcpy(p, "\x1b[3", 3); memcpy(p + 3, ink[fg], (size_t)ink_len[fg]); p += 3 + ink_len[fg]; }
        memcpy(p, "\xe2\x96\x80", 3); p += 3;           /* upper half block */
    }
    p += sprintf(p, "\x1b[?2026l");
    send(out, (size_t)(p - out));
}

int main(int argc, char **argv) {
    long frames = 0;
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    seed = (uint32_t)t.tv_nsec ^ ((uint32_t)getpid() << 16);
    for (int i = 1; i < argc; i += 2) {
        if (i + 1 < argc && !strcmp(argv[i], "--seed")) seed = (uint32_t)strtoul(argv[i + 1], NULL, 10);
        else if (i + 1 < argc && !strcmp(argv[i], "--frames")) frames = strtol(argv[i + 1], NULL, 10);
        else { fprintf(stderr, "usage: flames [--seed N] [--frames N]\n"); return 2; }
    }
    if (!seed) seed = 1;
    int limited = frames > 0;

    if (tcgetattr(STDIN_FILENO, &saved_tty) == 0) {
        struct termios raw = saved_tty;
        have_tty = 1;
        raw.c_lflag &= ~(tcflag_t)(ICANON | ECHO);
        raw.c_cc[VMIN] = 0; raw.c_cc[VTIME] = 0;
        tcsetattr(STDIN_FILENO, TCSAFLUSH, &raw);
    }
    struct sigaction act = {.sa_handler = on_stop};     /* no SA_RESTART: a write must end */
    sigaction(SIGINT, &act, NULL); sigaction(SIGTERM, &act, NULL); sigaction(SIGHUP, &act, NULL);
    act.sa_handler = on_resize;
    sigaction(SIGWINCH, &act, NULL);
    signal(SIGPIPE, SIG_IGN);
    make_palette();
    say("\x1b[?1049h\x1b[?25l\x1b[?7l");

    while (!stop) {
        char key;
        if (have_tty && read(STDIN_FILENO, &key, 1) == 1) break;
        if (resized) { resized = 0; resize(); if (stop) break; }
        advance_shape();
        int steps = (H + 19) / 38;                      /* up the screen in about 1.6 s */
        for (int s = 0; s < (steps ? steps : 1); s++) burn(s);
        paint();
        show();
        if (limited) { if (--frames <= 0) break; continue; }
        t.tv_nsec += 1000000000L / FPS;
        if (t.tv_nsec >= 1000000000L) { t.tv_nsec -= 1000000000L; t.tv_sec++; }
        struct timespec at;
        clock_gettime(CLOCK_MONOTONIC, &at);
        /* Behind, on a slow machine or after sleep: go on from here. */
        if (at.tv_sec > t.tv_sec || (at.tv_sec == t.tv_sec && at.tv_nsec > t.tv_nsec)) t = at;
        else clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL);
    }
    restore();
    return 0;
}

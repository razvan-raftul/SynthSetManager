/* Motorul de sunet: cântă programele HD-1 și combi-urile de Kronos pe calculator, după octeții lor din PCG.
   Pozițiile octeților sunt din Prog_HD-1.txt, CombiAndSongTimbreSet.txt și Effect.txt (Korg); timpii anvelopelor, frecvențele LFO,
   pașii filtrului (1/10 de octavă) și sursele de modulație din Parameter Guide. Formele filtrelor, distorsiunii și reverb-ului sunt refăcute.
   gcc -O3 -ffast-math -shared -o motor.dll motor.c */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif
#if defined(__SSE__) || defined(__x86_64__)
#include <xmmintrin.h>
#endif
#define BL 16
#define MAXV 160
#define TAPS 16
#define FAZE 256
#define NTAB 7
#define PI 3.14159265358979f
typedef const uint8_t *B;
#define S8(x) ((int)(int8_t)(x))
static float SR = 48000;
static float sinc[NTAB][FAZE + 1][TAPS];
static const float TABR[NTAB] = {1.0f, 1.3f, 1.7f, 2.2f, 3.0f, 4.2f, 6.0f};

static inline float lim(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static uint32_t sam = 22222;
static inline float rnd(void) { sam = sam * 1664525u + 1013904223u; return (int32_t)sam / 2147483648.0f; }

typedef struct { const int16_t *d; int n, a, z; float rate; } Smp;            /* z = sfârșitul buclei, fără el; 0 = fără buclă */
typedef struct { uint8_t jos, sus, baza, fix, vj, vs; float ton, vol; int s, s2; } Zona;
typedef struct { Zona *k; int n; } Ms;

/* ---------------------------------------------------------------- tabele din manual */
static float tab(const float *x, const float *y, int n, float v) {
    if (v <= x[0]) return y[0];
    for (int i = 1; i < n; i++) if (v <= x[i]) { float t = (v - x[i-1]) / (x[i] - x[i-1]); return y[i-1] * powf(y[i] / y[i-1], t); }
    return y[n-1];
}
static float eg_timp(float v) {
    static const float x[] = {0,10,20,30,40,50,60,70,80,90,99}, y[] = {.000667f,.010f,.044f,.104f,.224f,.464f,.944f,1.8f,3.8f,10.9f,87.3f};
    return tab(x, y, 11, v);
}
static float lfo_hz(float v) {
    static const float x[] = {0,1,2,3,5,7,10,20,30,40,50,60,70,80,90,96,97,98,99,100}, y[] = {.0143f,.0191f,.0248f,.0315f,.0477f,.0677f,.125f,.46f,.979f,1.79f,2.84f,4.14f,5.69f,7.49f,9.53f,15,17.5f,21,26.25f,32};
    return tab(x, y, 20, v);
}
static float semi115(int v) {            /* -12.00..+12.00 în 115 pași */
    float a = abs(v), r = a <= 50 ? a * .01f : a <= 60 ? .5f + (a - 50) * .05f : 1 + (a - 60) * .2f;
    return v < 0 ? -r : r;
}
static float taiere(float v) { return lim(261.63f * exp2f((v - 30) * .1f), 12, SR * .47f); }
static const float NOTA_BAZA[10] = {.125f,.1666667f,.25f,.3333333f,.5f,.6666667f,1,1.3333333f,2,4};

/* ---------------------------------------------------------------- efecte */
enum { O_GAIN, O_EQ, O_DYN, O_TUB, O_OD, O_COR, O_FAZ, O_DEL, O_REV, O_ER, O_TREM, O_WAH, O_TALK, O_DEC, O_PIT, O_EXC, O_REZ, O_ROT, O_RING, O_ENS, O_MULTE };
typedef struct { float b0, b1, b2, a1, a2, z[2][2]; } Bq;
typedef struct { int fel, masca; float p[40]; Bq q[8]; int nq; float *m[2]; int lung, w; float st[2][16]; float faza, faza2; float *rl[12]; int rn[12], rw[12]; float rd[12], *pre; int pn, pw; } Op;
typedef struct { int da, tip, n; float wet, trim, lvl; Op o[10]; } Fx;

static void bq_pune(Bq *q, int tip, float f, float Q, float g) {
    f = lim(f, 10, SR * .45f); Q = lim(Q, .1f, 40);
    float A = powf(10, g / 40), w = 2 * PI * f / SR, c = cosf(w), s = sinf(w), al = s / (2 * Q), a0, a1, a2, b0, b1, b2, r;
    switch (tip) {
    case 1: r = 2 * sqrtf(A) * s * .7071f; b0 = A*((A+1)-(A-1)*c+r); b1 = 2*A*((A-1)-(A+1)*c); b2 = A*((A+1)-(A-1)*c-r); a0 = (A+1)+(A-1)*c+r; a1 = -2*((A-1)+(A+1)*c); a2 = (A+1)+(A-1)*c-r; break;
    case 2: r = 2 * sqrtf(A) * s * .7071f; b0 = A*((A+1)+(A-1)*c+r); b1 = -2*A*((A-1)+(A+1)*c); b2 = A*((A+1)+(A-1)*c-r); a0 = (A+1)-(A-1)*c+r; a1 = 2*((A-1)-(A+1)*c); a2 = (A+1)-(A-1)*c-r; break;
    case 3: b0 = b2 = (1-c)/2; b1 = 1-c; a0 = 1+al; a1 = -2*c; a2 = 1-al; break;
    case 4: b0 = b2 = (1+c)/2; b1 = -(1+c); a0 = 1+al; a1 = -2*c; a2 = 1-al; break;
    case 5: b0 = al; b1 = 0; b2 = -al; a0 = 1+al; a1 = -2*c; a2 = 1-al; break;
    case 6: b0 = b2 = 1; b1 = -2*c; a0 = 1+al; a1 = -2*c; a2 = 1-al; break;
    default: b0 = 1+al*A; b1 = -2*c; b2 = 1-al*A; a0 = 1+al/A; a1 = -2*c; a2 = 1-al/A;
    }
    q->b0 = b0/a0; q->b1 = b1/a0; q->b2 = b2/a0; q->a1 = a1/a0; q->a2 = a2/a0;
}
static inline float bq(Bq *q, int c, float x) {
    float y = q->b0 * x + q->z[c][0];
    q->z[c][0] = q->b1 * x - q->a1 * y + q->z[c][1];
    q->z[c][1] = q->b2 * x - q->a2 * y;
    return y;
}
static float *mem(int n) { return (float *)calloc(n, sizeof(float)); }
static inline float citeste(const float *m, int n, int w, float d) {         /* întârziere fracționară */
    float p = w - d; while (p < 0) p += n;
    int i = (int)p; float f = p - i; int j = i + 1 >= n ? 0 : i + 1; if (i >= n) i = 0;
    return m[i] + f * (m[j] - m[i]);
}
static inline float unda(float f, int sinus) { f -= floorf(f); return sinus ? sinf(2 * PI * f) : f < .25f ? 4 * f : f < .75f ? 2 - 4 * f : 4 * f - 4; }
static inline float formez(float x, float sh) { if (!sh) return x; float u = (x + 1) * .5f; return 2 * powf(lim(u, 0, 1), exp2f(-2 * sh)) - 1; }
static const float VOC[5][3] = {{800, 1150, 2900}, {270, 2290, 3010}, {325, 700, 2530}, {400, 2000, 2800}, {450, 800, 2830}};   /* A I U E O */

static void op_pregateste(Op *o) {
    float *p = o->p; int i;
    switch (o->fel) {
    case O_EQ: o->nq = (int)p[0]; for (i = 0; i < o->nq && i < 8; i++) bq_pune(&o->q[i], (int)p[1+4*i], p[2+4*i], p[3+4*i], p[4+4*i]); break;
    case O_TUB: case O_OD: bq_pune(&o->q[0], 4, p[0] > 0 ? p[0] : 8, .7f, 0); bq_pune(&o->q[1], 3, p[1] > 0 ? p[1] : 22000, .7f, 0); bq_pune(&o->q[2], 4, 12, .7f, 0); break;
    case O_COR: case O_ENS: o->lung = (int)(SR * .12f); break;
    case O_DEL: { float t = p[0]; for (i = 1; i < 5; i++) if (p[i] > t) t = p[i]; o->lung = (int)(SR * (t + .05f)) + 64; } break;
    case O_PIT: o->lung = (int)(SR * (1.1f + p[1])) ; break;
    case O_EXC: bq_pune(&o->q[0], 4, p[1], .7f, 0); o->lung = (int)(SR * .06f) + 8; break;
    case O_ROT: o->lung = (int)(SR * .02f) + 8; bq_pune(&o->q[0], 3, 800, .7f, 0); bq_pune(&o->q[1], 4, 800, .7f, 0); break;
    case O_REZ: o->lung = (int)(SR / 16) + 8; break;
    case O_ER: o->lung = (int)(SR * (p[0] + p[1] + .01f)) + 8; break;
    case O_TALK: for (i = 0; i < 3; i++) bq_pune(&o->q[i], 5, VOC[0][i], 6, 0); break;
    case O_WAH: bq_pune(&o->q[0], 5, 800, 3, 0); break;
    case O_MULTE: bq_pune(&o->q[0], 3, p[0], .7f, 0); bq_pune(&o->q[1], 3, p[1], .7f, 0); bq_pune(&o->q[2], 4, p[1], .7f, 0); break;
    case O_REV: {       /* 0 timp, 1 damp 0-1, 2 predelay, 3 thru, 4 er, 5 rev, 6 mărime, 7 difuzie, 8 bas dB, 9 mod */
        static const float L[8] = {.0297f,.0371f,.0411f,.0437f,.0533f,.0613f,.0677f,.0797f}, D[4] = {.0047f,.0036f,.0127f,.0093f};
        for (i = 0; i < 8; i++) { o->rn[i] = (int)(SR * L[i] * p[6]) | 1; o->rd[i] = powf(10, -3 * o->rn[i] / (SR * (p[0] > .05f ? p[0] : .05f))); o->rl[i] = mem(o->rn[i] + 64); }
        for (i = 0; i < 4; i++) { o->rn[8+i] = (int)(SR * D[i]) | 1; o->rl[8+i] = mem(o->rn[8+i] + 8); }
        o->pn = (int)(SR * (p[2] + .1f)) + 8; o->pre = mem(o->pn); } break;
    }
    if (o->lung) { o->m[0] = mem(o->lung); o->m[1] = mem(o->lung); }
}
static void op_elibereaza(Op *o) { free(o->m[0]); free(o->m[1]); free(o->pre); for (int i = 0; i < 12; i++) free(o->rl[i]); }

static inline float satura(float x, float s, float b) {                       /* tub: s = 0 liniar, 1 tare; b = polarizarea */
    float k = 1 + 6 * s, d = .35f * b * s, y = tanhf(k * x + d) - tanhf(d);
    return x * (1 - s) + s * y / (1 + 1.2f * s);
}

static void op_trece(Op *o, float *L, float *R) {
    float *p = o->p, *X[2] = {L, R}; int i, c;
    switch (o->fel) {
    case O_GAIN: for (i = 0; i < BL; i++) { L[i] *= p[0]; R[i] *= p[1]; } break;
    case O_EQ: for (c = 0; c < 2; c++) for (int k = 0; k < o->nq; k++) for (i = 0; i < BL; i++) X[c][i] = bq(&o->q[k], c, X[c][i]); break;
    case O_DYN: {       /* 0 fel (0 comp, 1 limiter, 2 expander, 3 poartă), 1 prag dB, 2 raport, 3 atac, 4 revenire, 5 genunchi, 6 gain dB, 7 separat */
        float at = 1 - expf(-BL / (SR * (p[3] > 1e-5f ? p[3] : 1e-5f))), re = 1 - expf(-BL / (SR * (p[4] > .001f ? p[4] : .001f)));
        float v[2] = {0, 0};
        for (c = 0; c < 2; c++) for (i = 0; i < BL; i++) { float a = fabsf(X[c][i]); if (a > v[c]) v[c] = a; }
        if (!p[7]) v[0] = v[1] = v[0] > v[1] ? v[0] : v[1];
        for (c = 0; c < 2; c++) {
            float *e = &o->st[c][0]; *e += (v[c] - *e) * (v[c] > *e ? at : re);
            float d = 20 * log10f(*e + 1e-6f) - p[1], g = 0, k = p[5];
            if (p[0] < 2) { if (d > k / 2) g = -d * (1 - 1 / p[2]); else if (d > -k / 2 && k > 0) { float t = d + k / 2; g = -t * t / (2 * k) * (1 - 1 / p[2]); } }
            else if (d < 0) g = lim(d * (p[2] - 1), p[0] == 3 ? -90 : -60, 0);
            g = powf(10, (g + p[6]) / 20);
            float g0 = o->st[c][1] ? o->st[c][1] : g, s = (g - g0) / BL;
            for (i = 0; i < BL; i++) X[c][i] *= g0 += s;
            o->st[c][1] = g;
        } } break;
    case O_TUB: {       /* 0 taie jos, 1 taie sus, 2 gain lin, 3 saturația, 4 polarizarea, 5 semnul, 6 ieșirea */
        for (c = 0; c < 2; c++) for (i = 0; i < BL; i++) {
            float x = bq(&o->q[1], c, bq(&o->q[0], c, X[c][i])) * p[2];
            X[c][i] = bq(&o->q[2], c, satura(x, p[3], p[4])) * p[5] * p[6];
        } } break;
    case O_OD:          /* 0 taie jos, 1 taie sus, 2 gain, 3 ieșirea, 4 direct, 5 tare */
        for (c = 0; c < 2; c++) for (i = 0; i < BL; i++) {
            float x = bq(&o->q[0], c, X[c][i]), y = p[5] ? tanhf(3 * tanhf(p[2] * x + .15f)) : tanhf(p[2] * x + .1f);
            X[c][i] = bq(&o->q[2], c, bq(&o->q[1], c, y)) * p[3] + x * p[4];
        } break;
    case O_COR: {       /* 0,1 predelay, 2 adânc s, 3 Hz, 4 sinus, 5 faza dr, 6 feedback, 7 damp */
        float pas = p[3] / SR;
        for (i = 0; i < BL; i++) {
            for (c = 0; c < 2; c++) {
                float d = (p[c] + p[2] * (1 + unda(o->faza + (c ? p[5] : 0), (int)p[4]))) * SR + 2;
                float y = citeste(o->m[c], o->lung, o->w, lim(d, 1, o->lung - 4));
                o->st[c][0] += (y - o->st[c][0]) * (1 - p[7]);
                o->m[c][o->w] = X[c][i] + o->st[c][0] * p[6];
                X[c][i] = y;
            }
            if (++o->w >= o->lung) o->w = 0;
            o->faza += pas; if (o->faza >= 1) o->faza -= 1;
        } } break;
    case O_ENS: {
        for (i = 0; i < BL; i++) {
            float x = .5f * (L[i] + R[i]), y[3]; o->m[0][o->w] = x;
            for (c = 0; c < 3; c++) y[c] = citeste(o->m[0], o->lung, o->w, (.009f + p[1] * .004f * (sinf(2*PI*(o->faza + c / 3.f)) + .25f * sinf(2*PI*(o->faza2 + c / 3.f)))) * SR);
            L[i] = .7f * (y[0] + y[1]); R[i] = .7f * (y[2] + y[1]);
            if (++o->w >= o->lung) o->w = 0;
            o->faza += p[0] / SR; if (o->faza >= 1) o->faza -= 1; o->faza2 += p[0] * 9 / SR; if (o->faza2 >= 1) o->faza2 -= 1;
        } } break;
    case O_FAZ: {       /* 0 centrul 0-1, 1 adânc, 2 Hz, 3 sinus, 4 faza dr, 5 feedback, 6 forma */
        for (c = 0; c < 2; c++) {
            float u = formez(unda(o->faza + (c ? p[4] : 0), (int)p[3]), p[6]), f = lim(120 * exp2f(7 * lim(p[0] + .5f * p[1] * u, 0, 1)), 60, 14000), t = tanf(PI * f / SR), a = (t - 1) / (t + 1);
            for (i = 0; i < BL; i++) {
                float x = X[c][i] + o->st[c][15] * p[5] * .9f, y = x;
                for (int k = 0; k < 6; k++) { float z = a * y + o->st[c][k]; o->st[c][k] = y - a * z; y = z; }
                o->st[c][15] = y; X[c][i] = .5f * (X[c][i] + y) * 1.4f;
            }
        }
        o->faza += p[2] * BL / SR; if (o->faza >= 1) o->faza -= 1; } break;
    case O_DEL: {       /* 0 L, 1 R, 2 C, 3 tap1 L/R, 4 -, 5..8 nivele L R C tap1, 9 fbL, 10 fbR, 11 mod (0 stereo, 1 LCR mono, 2 multitap), 12 încrucișat, 13 damp sus, 14 damp jos, 15 lat, 16 mod Hz, 17 mod s */
        int mono = p[11] == 1; float ds = 1 - .97f * p[13], dj = .25f * p[14] * p[14];
        for (i = 0; i < BL; i++) {
            float a = L[i], b = R[i], y, z, l, r;
            if (mono) {
                a = b = .5f * (a + b);
                float cc = citeste(o->m[0], o->lung, o->w, p[2] * SR + 1);
                l = citeste(o->m[1], o->lung, o->w, p[0] * SR + 1) * p[5]; r = citeste(o->m[1], o->lung, o->w, p[1] * SR + 1) * p[6];
                o->st[0][0] += (cc - o->st[0][0]) * ds; o->st[0][1] += (o->st[0][0] - o->st[0][1]) * dj;
                o->m[0][o->w] = a + (o->st[0][0] - o->st[0][1]) * p[9]; o->m[1][o->w] = a;
                float m = cc * p[7], w = p[15]; L[i] = m + l * (.5f + .5f * w) + r * (.5f - .5f * w); R[i] = m + r * (.5f + .5f * w) + l * (.5f - .5f * w);
            } else {
                float md = p[17] ? p[17] * (1 + sinf(2 * PI * o->faza)) * SR : 0;
                y = citeste(o->m[0], o->lung, o->w, p[0] * SR + 1 + md); z = citeste(o->m[1], o->lung, o->w, p[1] * SR + 1 + md);
                l = y; r = z;
                if (p[11] == 2) { float s = p[15]; float t1 = citeste(o->m[0], o->lung, o->w, p[3] * SR + 1) * p[8], t2 = citeste(o->m[1], o->lung, o->w, p[3] * SR + 1) * p[8];
                    if (p[12] > 1) { l = .5f * ((1 + s) * t1 + (1 - s) * y) ; r = .5f * ((1 - s) * t2 + (1 + s) * z); if (s == 0) { l = .7f * (t1 + y); r = .7f * (t2 + z); } } else { l += t1; r += t2; } }
                float q[2] = {y, z};
                for (c = 0; c < 2; c++) { o->st[c][0] += (q[c] - o->st[c][0]) * ds; o->st[c][1] += (o->st[c][0] - o->st[c][1]) * dj; q[c] = o->st[c][0] - o->st[c][1]; }
                int cr = p[12] == 1;
                o->m[0][o->w] = a + q[cr] * p[9]; o->m[1][o->w] = b + q[!cr] * p[10];
                L[i] = l; R[i] = r;
                if (p[17]) { o->faza += p[16] / SR; if (o->faza >= 1) o->faza -= 1; }
            }
            if (++o->w >= o->lung) o->w = 0;
        } } break;
    case O_REV: {
        float ds = 1 - .92f * p[1], bas = p[8];
        float md = p[9] * 14;
        o->faza += .31f * BL / SR; if (o->faza >= 1) o->faza -= 1;
        float mo[2] = {md * (1 + sinf(2 * PI * o->faza)), md * (1 + cosf(2 * PI * o->faza))};
        for (i = 0; i < BL; i++) {
            float x = .5f * (L[i] + R[i]); o->pre[o->pw] = x;
            float d = citeste(o->pre, o->pn, o->pw, p[2] * SR + 1), el = 0, er = 0;
            d += x * p[3];
            if (p[4]) { static const float T[6] = {.011f,.017f,.023f,.031f,.041f,.053f}, A[6] = {.8f,-.7f,.6f,.5f,-.42f,.35f};
                for (int k = 0; k < 6; k++) { float e = citeste(o->pre, o->pn, o->pw, lim((p[2] + T[k] * p[6]) * SR, 1, o->pn - 3)) * A[k]; if (k & 1) er += e; else el += e; } }
            if (++o->pw >= o->pn) o->pw = 0;
            for (int k = 8; k < 12; k++) { float *m = o->rl[k]; int w = o->rw[k]; float g = .3f + .45f * p[7], z = m[w], v = d - g * z; m[w] = v; d = z + g * v; if (++w >= o->rn[k]) w = 0; o->rw[k] = w; }
            float y[8], s = 0;
            for (int k = 0; k < 8; k++) {
                int w = o->rw[k], n = o->rn[k];
                float z = k < 2 && md ? citeste(o->rl[k], n, w, lim(n - 1 - mo[k], 2, n - 1)) : o->rl[k][w];
                o->st[0][k] += (z - o->st[0][k]) * ds; float q = o->st[0][k];
                if (bas != 1) { o->st[1][k] += (q - o->st[1][k]) * .025f; q += o->st[1][k] * (bas - 1); }
                y[k] = q * o->rd[k]; s += y[k];
            }
            s *= .25f;
            for (int k = 0; k < 8; k++) { o->rl[k][o->rw[k]] = y[k] - s + (k & 1 ? d : -d) * .5f; if (++o->rw[k] >= o->rn[k]) o->rw[k] = 0; }
            L[i] = .62f * (y[0] - y[2] + y[4] - y[6]) * p[5] + el * p[4] * .6f;
            R[i] = .62f * (y[1] - y[3] + y[5] - y[7]) * p[5] + er * p[4] * .6f;
        } } break;
    case O_ER:          /* 0 timp, 1 predelay, 2 tipul */
        for (i = 0; i < BL; i++) {
            float x = .5f * (L[i] + R[i]), l = 0, r = 0; o->m[0][o->w] = x;
            for (int k = 0; k < 14; k++) { float t = (k + 1) / 14.f, tt = powf(t, 1.25f) * p[0] + p[1], a = p[2] >= 3 ? t : p[2] >= 1 ? (1 - t) + .1f : (1 - t) * (1 - t) + .05f; float y = citeste(o->m[0], o->lung, o->w, tt * SR) * a * ((k * 7 & 4) ? -1 : 1); if (k & 1) r += y; else l += y; }
            if (++o->w >= o->lung) o->w = 0;
            L[i] = l * .6f; R[i] = r * .6f;
        } break;
    case O_TREM: {      /* 0 adânc, 1 Hz, 2 unda, 3 forma, 4 faza dr, 5 pan */
        for (c = 0; c < 2; c++) {
            float f = o->faza + (c ? p[4] : 0); f -= floorf(f);
            float u = p[2] == 2 ? sinf(2*PI*f) * 1.3f : p[2] == 3 ? 2 * f - 1 : p[2] == 4 ? 1 - 2 * f : unda(f, p[2] == 1);
            float g = 1 - p[0] * .5f * (1 - lim(formez(lim(u, -1, 1), p[3]), -1, 1)), g0 = o->st[c][2], s = (g - g0) / BL;
            for (i = 0; i < BL; i++) X[c][i] *= g0 += s; o->st[c][2] = g;
        }
        o->faza += p[1] * BL / SR; if (o->faza >= 1) o->faza -= 1; } break;
    case O_WAH: {       /* 0 f jos, 1 f sus, 2 Q, 3 fel (0 auto, 1 LFO, 2 manual), 4 manual, 5 sensibil, 6 Hz, 7 ieșirea, 8 tip filtru (5 BP, 3 LP, 4 HP, 6 BR) */
        float v = 0; for (i = 0; i < BL; i++) { float a = fabsf(L[i] + R[i]) * .5f; if (a > v) v = a; }
        o->st[0][0] += (v - o->st[0][0]) * (v > o->st[0][0] ? .15f : .004f);
        float u = p[3] == 0 ? lim(o->st[0][0] * p[5] * 6, 0, 1) : p[3] == 1 ? .5f + .5f * unda(o->faza, 0) : p[4];
        o->faza += p[6] * BL / SR; if (o->faza >= 1) o->faza -= 1;
        Bq t = o->q[0]; bq_pune(&o->q[0], (int)p[8], p[0] * powf(p[1] / p[0], u), p[2], 0); memcpy(o->q[0].z, t.z, sizeof t.z);
        for (c = 0; c < 2; c++) for (i = 0; i < BL; i++) X[c][i] = bq(&o->q[0], c, X[c][i]) * p[7]; } break;
    case O_TALK: {      /* 0 jos, 1 mijloc, 2 sus, 3 poziția, 4 LFO, 5 Hz, 6 mutare, 7 rezonanța */
        float u = p[4] ? .5f + .5f * unda(o->faza, 0) : p[3]; o->faza += p[5] * BL / SR; if (o->faza >= 1) o->faza -= 1;
        const float *a = VOC[(int)p[u < .5f ? 0 : 1]], *b = VOC[(int)p[u < .5f ? 1 : 2]]; float t = u < .5f ? u * 2 : u * 2 - 1;
        for (i = 0; i < 3; i++) { Bq z = o->q[i]; bq_pune(&o->q[i], 5, (a[i] + (b[i] - a[i]) * t) * p[6], 2 + 14 * p[7], 0); memcpy(o->q[i].z, z.z, sizeof z.z); }
        for (i = 0; i < BL; i++) { float x = .5f * (L[i] + R[i]), y = bq(&o->q[0], 0, x) + .6f * bq(&o->q[1], 0, x) + .35f * bq(&o->q[2], 0, x); L[i] = R[i] = y * 2.2f; } } break;
    case O_DEC:         /* 0 Hz, 1 trepte, 2 ieșirea, 3 damp */
        for (i = 0; i < BL; i++) {
            o->faza += p[0] / SR; if (o->faza >= 1) { o->faza -= 1; for (c = 0; c < 2; c++) o->st[c][0] = roundf(X[c][i] * p[1]) / p[1]; }
            for (c = 0; c < 2; c++) { o->st[c][1] += (o->st[c][0] - o->st[c][1]) * (1 - .95f * p[3]); X[c][i] = o->st[c][1] * p[2]; }
        } break;
    case O_PIT: {       /* 0 raport, 1 întârziere, 2 feedback, 3 damp */
        float win = .045f * SR, pas = (1 - p[0]) / win;
        for (i = 0; i < BL; i++) {
            float f = o->faza, g = f + .5f; if (g >= 1) g -= 1;
            for (c = 0; c < 2; c++) {
                float d0 = p[1] * SR + 2, y = citeste(o->m[c], o->lung, o->w, d0 + f * win) * sinf(PI * f) * sinf(PI * f) + citeste(o->m[c], o->lung, o->w, d0 + g * win) * sinf(PI * g) * sinf(PI * g);
                o->st[c][0] += (y - o->st[c][0]) * (1 - .95f * p[3]); o->m[c][o->w] = X[c][i] + o->st[c][0] * p[2]; X[c][i] = y;
            }
            if (++o->w >= o->lung) o->w = 0;
            o->faza += pas; o->faza -= floorf(o->faza);
        } } break;
    case O_EXC:         /* 0 amestec, 1 Hz, 2,3 întârzieri, 4 adânc */
        for (i = 0; i < BL; i++) {
            float x[2] = {L[i], R[i]}; o->m[0][o->w] = L[i]; o->m[1][o->w] = R[i];
            for (c = 0; c < 2; c++) { float h = bq(&o->q[0], c, x[c]), y = tanhf(3 * h); X[c][i] = x[c] + p[0] * (y * y * (h > 0 ? 1 : -1) * .5f + .5f * y) + p[4] * .5f * citeste(o->m[!c], o->lung, o->w, p[2 + c] * SR + 1); }
            if (++o->w >= o->lung) o->w = 0;
        } break;
    case O_REZ:         /* pe voce: 0 Hz, 1 rezonanța, 2 damp, 3 nivel, 4 pan; a doua de la 5 */
        for (i = 0; i < BL; i++) {
            float x = .5f * (L[i] + R[i]), l = 0, r = 0;
            for (c = 0; c < 2; c++) { float *q = p + 5 * c, y = citeste(o->m[c], o->lung, o->w, lim(SR / q[0], 2, o->lung - 3)); o->st[c][0] += (y - o->st[c][0]) * (1 - .9f * q[2]); o->m[c][o->w] = x + o->st[c][0] * q[1] * .98f; l += y * q[3] * (1 - q[4]); r += y * q[3] * q[4]; }
            if (++o->w >= o->lung) o->w = 0;
            L[i] = l; R[i] = r;
        } break;
    case O_ROT:         /* 0 Hz cornul, 1 Hz basul, 2 adânc */
        for (i = 0; i < BL; i++) {
            float x = .5f * (L[i] + R[i]), j = bq(&o->q[0], 0, x), h = bq(&o->q[1], 0, x), s = sinf(2*PI*o->faza), t = sinf(2*PI*o->faza2); o->m[0][o->w] = h;
            float a = citeste(o->m[0], o->lung, o->w, (.0015f + .0006f * s) * SR + 1) * (1 + .45f * p[2] * s), b = citeste(o->m[0], o->lung, o->w, (.0015f - .0006f * s) * SR + 1) * (1 - .45f * p[2] * s);
            L[i] = a + j * (1 + .25f * t); R[i] = b + j * (1 - .25f * t);
            if (++o->w >= o->lung) o->w = 0;
            o->faza += p[0] / SR; if (o->faza >= 1) o->faza -= 1; o->faza2 += p[1] / SR; if (o->faza2 >= 1) o->faza2 -= 1;
        } break;
    case O_RING: for (i = 0; i < BL; i++) { float s = sinf(2*PI*o->faza); L[i] *= s; R[i] *= s; o->faza += p[0] / SR; if (o->faza >= 1) o->faza -= 1; } break;
    case O_MULTE:       /* limiter pe 3 benzi: 2 prag, 3 raport, 4 atac, 5 revenire, 6..8 decalaje, 9 gain */
        for (c = 0; c < 2; c++) for (i = 0; i < BL; i++) {
            float x = X[c][i], j = bq(&o->q[0], c, x), rest = x - j, m = bq(&o->q[1], c, rest), b[3] = {j, m, rest - m}, y = 0;
            for (int k = 0; k < 3; k++) { float *e = &o->st[c][k], a = fabsf(b[k]); *e += (a - *e) * (a > *e ? p[4] : p[5]); float pr = p[2] * p[6 + k]; y += *e > pr ? b[k] * powf(*e / pr, 1 / p[3] - 1) : b[k]; }
            X[c][i] = y * p[9];
        } break;
    }
}

static void fx_trece(Fx *f, float *L, float *R) {
    if (!f->da || !f->n) return;
    float a[BL], b[BL], dl[BL], dr[BL]; int i;
    for (i = 0; i < BL; i++) { dl[i] = L[i]; dr[i] = R[i]; a[i] = L[i] * f->trim; b[i] = R[i] * f->trim; }
    for (int k = 0; k < f->n; k++) {
        Op *o = &f->o[k];
        if (o->masca == 3) op_trece(o, a, b);
        else { float z[BL]; if (o->masca == 1) { memcpy(z, a, sizeof z); op_trece(o, a, z); } else { memcpy(z, b, sizeof z); op_trece(o, z, b); } }      /* efectele duble: unul pe stânga, altul pe dreapta */
    }
    float w = f->wet, d = 1 - fabsf(w);
    for (i = 0; i < BL; i++) { L[i] = dl[i] * d + a[i] * w * f->lvl; R[i] = dr[i] * d + b[i] * w * f->lvl; }
}

/* ---------------------------------------------------------------- voci */
typedef struct { int st; float v, de, la, t, dt, k; } Eg;       /* st: 0 atac, 1 cădere, 2 pantă, 3 ținut, 4 eliberare, 5 gata */
typedef struct { float f, val, in, tt, rv, rv2; int da; } Lfo;
typedef struct { float z1, z2; } Svf;
typedef struct { const Smp *s; double p; float g, ct; int c, inv, fix; } Cap;
typedef struct Prog Prog; typedef struct Scena Scena;
typedef struct {
    int on, osc, nota, vel, rel, tinut, lasat, unis; uint32_t vechi; Scena *S; Prog *P; B o;
    Cap h[6]; int nh, nc; float baza, aluneca, pas; Eg ae, fe, pe; Lfo l1, l2; Svf fa[2][2], fb[2][2], lb[2]; float dc[2], dcx[2];
    float gL, gR, kt, akt, panr, pau, det, upan, stinge, oprit, ms1, ms2, mst[2]; int inceput, keyoff;
} Voce;
struct Prog {
    uint8_t r[4960], t[188]; int timbru, tobe, mono, legato, prio; Ms ms[2][8];
    float scala[12], lfoc; Lfo lc; int tin[32], nt, viteze[32]; float ult; int are_ult; Bq eq[2][3]; int eqda[2]; float eqt[2];
    float bus[2][2][BL]; int folosit[2];
};
struct Scena {
    Prog p[16]; int np, id; Fx fx[16]; uint8_t c[1200]; int com; float cu[13][2][BL]; float liniste; volatile int activa, gata;
};
typedef struct { int fel, a, b, c; float f; void *p; } Ev;
typedef struct {
    Smp *s; int ns, cap; Voce v[MAXV]; Scena *cur, *L[64]; int nl; uint32_t ceas;
    volatile uint32_t wr, rd; Ev q[1024]; float cc[128], bend, at, ribon, tempo, vol, gain; int sus, trans, n_scene; float rest[2][BL]; int nrest; float varf;
} Motor;
static Motor *E0;

static void tabele(void) {
    for (int t = 0; t < NTAB; t++) for (int f = 0; f <= FAZE; f++) {
        float s = 0, fc = .96f / TABR[t];
        for (int i = 0; i < TAPS; i++) { float x = i - (TAPS / 2 - 1) - f / (float)FAZE, w = fabsf(x) >= TAPS / 2 ? 0 : .42f + .5f * cosf(PI * x / (TAPS / 2)) + .08f * cosf(2 * PI * x / (TAPS / 2)); float y = fabsf(x) < 1e-6f ? fc : sinf(PI * fc * x) / (PI * x); sinc[t][f][i] = y * w; s += y * w; }
        for (int i = 0; i < TAPS; i++) sinc[t][f][i] /= s * 32768;
    }
}

static float ramp(B k, int nota, float mare, float mic) {         /* keyboard track: octave față de centru, cu pantele lui; k = Low, Center, High, apoi 4 pante */
    int lo = k[0], ce = k[1], hi = k[2]; float s = 0;
    int a, b, r1, r2;
    if (nota == ce) return 0;
    if (nota < ce) { a = nota < lo ? ce - lo : ce - nota; b = nota < lo ? lo - nota : 0; r1 = S8(k[4]); r2 = S8(k[3]); }
    else { a = nota > hi ? hi - ce : nota - ce; b = nota > hi ? nota - hi : 0; r1 = S8(k[5]); r2 = S8(k[6]); }
    if (abs(r1) >= 100) return r1 > 0 ? mare * 100 : -mare * 100;
    if (abs(r2) >= 100 && b) return r2 > 0 ? mare * 100 : -mare * 100;
    (void)mic;
    s = (a * r1 + b * r2) / 12.f; return s;
}

static float ams(Motor *E, Voce *v, int src) {
    Prog *P = v->P; float x;
    switch (src) {
    case 1: return v->ms1; case 2: return v->ms2;
    case 5: return v->pe.v; case 6: return v->fe.v; case 7: return v->ae.v;
    case 8: return v->l1.val; case 9: return v->l2.val; case 10: return P->lc.val;
    case 11: return lim(v->kt / 250, -1, 1); case 12: return lim(v->akt, -1, 1);
    case 13: return lim(ramp(P->r + 2760, v->nota, 1, 1) / 250, -1, 1); case 14: return lim(ramp(P->r + 2767, v->nota, 1, 1) / 250, -1, 1);
    case 15: return lim((v->nota - 60) / 60.f, -1, 1);
    case 16: return v->vel / 127.f; case 17: x = v->vel / 127.f; return x * x * x;
    case 18: case 19: return E->at; case 20: return E->bend; case 21: return E->cc[1]; case 22: return E->cc[2];
    case 23: return lim(E->cc[1] + E->at * .5f, 0, 1); case 24: return lim(E->cc[2] + E->at * .5f, 0, 1);
    case 25: return E->cc[4]; case 26: return E->ribon; case 27: return E->cc[18];
    case 28: return E->cc[17] * 2 - 1; case 29: return E->cc[19] * 2 - 1; case 30: return E->cc[20] * 2 - 1; case 31: return E->cc[21] * 2 - 1;
    case 32: return E->cc[17]; case 33: return E->cc[19]; case 34: return E->cc[20]; case 35: return E->cc[21];
    case 36: return E->cc[64]; case 37: return E->cc[65]; case 38: return E->cc[66]; case 39: return E->cc[67];
    case 40: return (P->timbru ? v->S->c[4796 - 4793 + 1190] : P->r[2572]) >> 7; case 41: return (P->timbru ? v->S->c[1194] : P->r[2573]) >> 7;
    case 42: return E->cc[82]; case 43: return E->cc[83]; case 44: case 45: case 46: case 47: return E->cc[85 + src - 44];
    case 48: return lim(log2f(E->tempo / 120), -1, 1);
    case 49: case 50: case 51: case 52: return 1;
    }
    return 0;
}
static float mixer(Motor *E, Voce *v, B m, float *st) {           /* AMS Mixer */
    float a = ams(E, v, m[1]), b = ams(E, v, m[3]), x = S8(m[2]) / 99.f, y = S8(m[4]) / 99.f, s;
    switch (m[0] & 7) {
    case 0: return lim(a * x + b * y, -1, 1);
    case 1: return lim(a * lim(x + b * y, -1, 1), -1, 1);
    case 2: return lim(a * (int16_t)(m[6] | m[7] << 8) / 99.f + (int16_t)(m[8] | m[9] << 8) / 99.f, -1, 1);
    case 3: s = a > *st ? eg_timp(m[10]) : eg_timp(m[11]); *st += (a - *st) * (1 - expf(-BL / (SR * s) * 3)); return *st;
    case 4: s = S8(m[12]) / 99.f; return m[13] ? formez(a, s) : (a < 0 ? -1 : 1) * powf(fabsf(a), exp2f(-2 * s));
    case 5: s = m[5] - 1; return s > 0 ? roundf(a * s) / s : a;
    case 6: s = ams(E, v, m[15]); if (s * 99 >= S8(m[16])) return m[14] & 4 ? b : S8(m[18]) / 99.f; return m[14] & 2 ? a : S8(m[17]) / 99.f;
    }
    return 0;
}

static void eg_seg(Eg *e, int st, float la, float t, int curba) { e->st = st; e->de = e->v; e->la = la; e->t = 0; e->dt = BL / (SR * t); e->k = curba * .5f; if (e->dt >= 1) { e->v = la; e->t = 1; } }
/* nivelele: start, atac, break, sustain, release; timpii: atac, cădere, pantă, eliberare */
typedef struct { float n[5], t[4]; int c[4]; } EgP;
static float tmod(Motor *E, Voce *v, B o, const int *src, int n, int seg) {
    float x = 0; for (int i = 0; i < n; i++) if (o[src[i]]) x += S8(o[src[i] + 1 + seg]) * ams(E, v, o[src[i]]);
    return exp2f(lim(x / 8.25f, -6, 6));
}
static void eg_citeste(Motor *E, Voce *v, int care, EgP *e) {
    B r = v->P->r, o = v->o; int i; float a, b;
    if (care == 0) {            /* amplitudinea: 3151.. (față de o = zona oscilatorului, 2774) */
        B p = o + 377; a = ams(E, v, p[12]) * 1.5f;
        e->n[0] = p[0] + a * S8(p[13]); e->n[1] = p[2] + a * S8(p[14]); e->n[2] = p[4] + a * S8(p[15]); e->n[3] = p[6]; e->n[4] = 0;
        static const int s[3] = {16, 21, 26}; for (i = 0; i < 4; i++) { e->t[i] = eg_timp(p[1 + 2 * i]) * tmod(E, v, p, s, 3, i); e->c[i] = p[8 + i]; }
        for (i = 0; i < 5; i++) e->n[i] = lim(e->n[i] / 99, 0, 1);
    } else if (care == 1) {     /* filtrul: 3094.. */
        B p = o + 320; a = ams(E, v, p[13]) * 1.5f;
        e->n[0] = S8(p[0]) + a * S8(p[14]); e->n[1] = S8(p[2]) + a * S8(p[15]); e->n[2] = S8(p[4]) + a * S8(p[16]); e->n[3] = S8(p[6]); e->n[4] = S8(p[8]);
        static const int s[3] = {17, 22, 27}; for (i = 0; i < 4; i++) { e->t[i] = eg_timp(p[1 + 2 * i]) * tmod(E, v, p, s, 3, i); e->c[i] = p[9 + i]; }
        for (i = 0; i < 5; i++) e->n[i] = lim(e->n[i] / 99, -1, 1);
    } else {                    /* înălțimea: 2718.., sustain = 0 */
        B p = r + 2718; a = ams(E, v, p[12]) * 1.5f; b = ams(E, v, p[16]) * 1.5f;
        e->n[0] = S8(p[0]) + a * S8(p[13]) + b * S8(p[17]); e->n[1] = S8(p[2]) + a * S8(p[14]) + b * S8(p[18]); e->n[2] = S8(p[4]) + a * S8(p[15]) + b * S8(p[19]); e->n[3] = 0; e->n[4] = S8(p[7]);
        static const int T[4] = {1, 3, 5, 6}; float m = ams(E, v, p[20]);
        for (i = 0; i < 4; i++) { e->t[i] = eg_timp(p[T[i]]) * (i < 3 ? exp2f(lim(m * S8(p[21 + i]) / 8.25f, -6, 6)) : 1); e->c[i] = p[8 + i]; }
        for (i = 0; i < 5; i++) e->n[i] = lim(e->n[i] / 99, -1, 1);
    }
}
static void eg_start(Motor *E, Voce *v, Eg *e, int care) { EgP p; eg_citeste(E, v, care, &p); e->v = p.n[0]; eg_seg(e, 0, p.n[1], p.t[0], p.c[0]); }
static void eg_lasa(Motor *E, Voce *v, Eg *e, int care) { EgP p; if (e->st >= 4) return; eg_citeste(E, v, care, &p); eg_seg(e, 4, p.n[4], p.t[3], p.c[3]); }
static void eg_pas(Motor *E, Voce *v, Eg *e, int care) {
    if (e->st == 3 || e->st == 5) return;
    e->t += e->dt;
    if (e->t >= 1) {
        e->v = e->la;
        if (e->st == 4) { e->st = 5; return; }
        if (e->st == 2) { e->st = 3; return; }
        EgP p; eg_citeste(E, v, care, &p); eg_seg(e, e->st + 1, p.n[e->st + 2], p.t[e->st + 1], p.c[e->st + 1]); return;
    }
    float x = e->k > .01f ? (1 - expf(-e->k * e->t)) / (1 - expf(-e->k)) : e->t;
    e->v = e->de + (e->la - e->de) * x;
}

static float lfo_unda(Lfo *l, int w, float f) {
    float t;
    switch (w) {
    case 0: return unda(f, 0); case 1: return 1 - 2 * f; case 2: return f < .5f ? 1 : -1; case 3: return sinf(2 * PI * f);
    case 4: t = sinf(PI * f); return t * t;                     /* chitară: doar în sus */
    case 5: t = unda(f, 0); return t * fabsf(t); case 6: t = 1 - f; return 2 * t * t * t - 1; case 7: return 2 * f * f * f - 1;
    case 8: t = unda(f, 0); return roundf(t * 1.5f + .5f) / 1.5f - .3333f; case 9: t = unda(f, 0); return roundf(t * 2.5f + .5f) / 2.5f - .2f;
    case 10: return 1 - 2 * floorf(f * 4) / 3; case 11: return 1 - 2 * floorf(f * 6) / 5;
    case 12: case 13: case 14: return w == 14 ? (l->rv > 0 ? 1 : -1) : l->rv;
    default: return l->rv + (l->rv2 - l->rv) * f;
    }
}
/* p: unda/stop/keysync, frecvența, fin, faza, forma, sursa formei, int, offset, apoi; comun = Common LFO (are alt rând după offset) */
static void lfo_pas(Motor *E, Voce *v, Lfo *l, B p, int comun) {
    int w = p[0] & 63; float hz;
    if (!l->da) { l->da = 1; int f = S8(p[3]); l->f = f > 36 ? (rnd() + 1) * .5f : f / 72.f; l->f -= floorf(l->f); l->rv = rnd(); l->rv2 = rnd(); l->in = 0; l->tt = 0; }
    B q = comun ? p + 9 : p + 10;                                /* MIDI sync, ori */
    if (q[0] & 128) hz = E->tempo / 60 / (NOTA_BAZA[(q[0] & 15) % 10] * (q[1] ? q[1] : 1));
    else {
        float m; B a = q + 2;
        m = a[0] && v ? ams(E, v, a[0]) * (S8(a[1]) + (a[2] ? S8(a[3]) * ams(E, v, a[2]) : 0)) : 0;
        if (!comun && a[4] && v) m += ams(E, v, a[4]) * S8(a[5]);
        hz = lfo_hz(p[1] + p[2] / 99.f) * exp2f(lim(m / 16.5f, -6, 6));
    }
    float y = lfo_unda(l, w, l->f);
    if (w != 2 && w != 14) y = formez(y, lim((S8(p[4]) + (p[5] && v ? S8(p[6]) * ams(E, v, p[5]) : 0)) / 99.f, -1, 1));
    y = lim(y + S8(p[7]) / 99.f, -1, 1);
    if (!comun) {
        float d = p[8] ? eg_timp(p[8]) : 0, fi = p[9] ? eg_timp(p[9]) : 0; l->tt += BL / SR;
        l->in = l->tt < d ? 0 : fi > 0 ? lim((l->tt - d) / fi, 0, 1) : 1; y *= l->in;
        if (l->tt < d) { l->val = 0; return; }
    }
    l->val = y;
    if (!(p[0] & 64)) { l->f += hz * BL / SR; while (l->f >= 1) { l->f -= 1; l->rv = l->rv2; l->rv2 = rnd(); } }
}

static inline float pan_l(float p) { return cosf(p * PI / 2) * 1.41421f; }
static inline float pan_r(float p) { return sinf(p * PI / 2) * 1.41421f; }
static const Zona *gaseste(Ms *m, int nota, int vel) { for (int i = 0; i < m->n; i++) if (nota >= m->k[i].jos && nota <= m->k[i].sus && vel >= m->k[i].vj && vel <= m->k[i].vs) return &m->k[i]; return 0; }

static Voce *voce(Motor *E) {
    Voce *b = 0; uint32_t m = 0; int i;
    for (i = 0; i < MAXV; i++) if (!E->v[i].on) { b = &E->v[i]; break; }
    if (!b) for (i = 0; i < MAXV; i++) { uint32_t a = E->ceas - E->v[i].vechi + (E->v[i].rel ? 1u << 30 : 0); if (a >= m) { m = a; b = &E->v[i]; } }
    memset(b, 0, sizeof *b); return b;
}
static void stinge(Voce *v, float sec) { if (!v->stinge || 1 / (SR * sec) > v->stinge) v->stinge = 1 / (SR * sec); }
static void elibereaza(Motor *E, Voce *v) { if (v->rel) return; v->rel = 1; eg_lasa(E, v, &v->ae, 0); eg_lasa(E, v, &v->fe, 1); eg_lasa(E, v, &v->pe, 2); }

static void capete(Motor *E, Voce *v, B o, int osc, int nota, int vel) {
    int sus = 127; B vz = o + 176;
    for (int z = 0; z < 8 && v->nh < 5; z++) {
        int jos = z < 7 ? vz[3 * z] : 1, xf = z < 7 ? vz[3 * z + 1] : 0, cv = z < 7 ? vz[3 * z + 2] & 3 : 0; B q = o + 22 * z;
        int xs = z ? vz[3 * z - 2] : 0, cvs = z ? vz[3 * z - 1] & 3 : 0, top = z ? sus + xs : 127;     /* intră și în zona de trecere de deasupra */
        if (v->P->tobe && z) break;
        if ((q[0] & 3) && vel >= jos && vel <= top && v->P->ms[osc][z].n) {
            float g = q[20] / 127.f;
            if (xf && vel < jos + xf && cv < 2) { float t = (vel - jos + 1) / (float)(xf + 1); g *= cv ? sqrtf(t) : t; }
            if (z && vel > sus && cvs < 2) { float t = 1 - (vel - sus) / (float)(xs + 1); g *= cvs ? sqrtf(t) : t; }
            const Zona *k = gaseste(&v->P->ms[osc][z], nota, vel);
            if (k) for (int c = 0; c < 2; c++) {
                int s = c ? k->s2 : k->s; if (s < 0 || s >= E->ns) continue;
                Cap *h = &v->h[v->nh++]; h->s = &E->s[s]; h->p = 0; h->g = g * k->vol; h->c = k->s2 >= 0 ? 1 + c : 0; h->inv = q[21] >> 7; if (h->c) v->nc = 2;
                h->fix = k->fix; h->ct = (k->fix ? 0 : (nota - k->baza) * 100.f) + k->ton;
            }
        }
        sus = jos - 1; if (sus < 1 && z < 7 && !vz[3 * z + 3]) break;
    }
}

static float porta_timp(int v) { return eg_timp(v * 99 / 127.f); }   /* curba Korg a timpilor, pe scara 0-127 */

static void porneste(Motor *E, Scena *S, Prog *P, int nota, int vel, int legato) {
    B r = P->r; int dubla = (r[2558] & 7) == 1, un = r[2560] & 128 ? r[2560] & 31 : 1; if (un < 1) un = 1; if (un > 6) un = 6;
    int sel = P->timbru ? P->t[35] >> 2 & 3 : 0;
    for (int osc = 0; osc < 1 + dubla; osc++) {
        B o = r + 2774 + 466 * osc;
        if (sel && sel - 1 != osc) continue;
        if (nota < r[2684 + 2 * osc] || nota > r[2685 + 2 * osc] || vel < o[198] || vel > (o[199] ? o[199] : 127) || (o[425] & 1)) continue;
        for (int u = 0; u < un; u++) {
            Voce *v = voce(E); v->S = S; v->P = P; v->o = o; v->osc = osc; v->nota = nota; v->vel = vel; v->nc = 1; v->unis = un; v->vechi = E->ceas++;
            capete(E, v, o, osc, nota, vel);
            if (!v->nh) continue;
            v->on = 1; v->kt = ramp(o + 354, nota, 1, 1);
            { float x = ramp(o + 411, nota, 1, 1), d = x < 0 ? x / 95 : x / 99; v->akt = lim(d, -1, 1); }
            if (un > 1) { float c = un > 1 ? 2.f * u / (un - 1) - 1 : 0, th = (r[2562] & 15) / 9.f; v->det = (c * (1 - .35f * th * fabsf(sinf(u * 2.4f)))) * r[2561] * .5f; v->upan = ((u & 1) ? 1 : -1) * (un & 1 && u == un / 2 ? 0 : 1) * r[2567] / 200.f; }
            v->panr = (o[419] & 127) == 0 ? (rnd() + 1) * .5f : -1;
            int ds = o[197] & 127; v->keyoff = ds == 0x61; v->pau = v->keyoff ? 1e9f : 5 * powf(ds / 96.f, 2.5f);
            if (P->timbru) { int d = P->t[10] | P->t[11] << 8; if (!(P->t[12] & 128) && d <= 6000) v->pau += d * .001f; else if (P->t[12] & 128) v->pau += NOTA_BAZA[(P->t[12] & 15) % 10] * P->t[13] * 60 / E->tempo; }
            int pf = o[250], pt = o[251]; if (P->timbru && P->t[36] != 255) { pt = P->t[36]; pf |= 1; }
            if (((pf & 1) || E->cc[65] > .5f) && P->are_ult && (!(pf & 2) || legato)) { float d = (P->ult - nota) * 100, t = porta_timp(pt); if (fabsf(d) > 1) { v->aluneca = d; if (!(pf & 4)) t *= fabsf(d) / 1200; v->pas = fabsf(d) / (t * SR) * BL; } }
            if (!v->pau) { v->inceput = 1; eg_start(E, v, &v->pe, 2); eg_start(E, v, &v->fe, 1); eg_start(E, v, &v->ae, 0); }
            if (!(o[202] & 128)) v->l1.da = 0;
        }
    }
    P->ult = nota; P->are_ult = 1;
}
static void nota_on(Motor *E, Scena *S, int nota, int vel) {
    for (int k = 0; k < S->np; k++) {
        Prog *P = &S->p[k]; B t = P->t; int n = nota;
        if (P->timbru) { if (!(t[2] >> 5 & 7) || t[2] >> 5 > 1 || (t[34] & 128) || n < t[38] || n > t[37] || vel < t[41] || vel > (t[40] ? t[40] : 127)) continue; }
        if (P->nt < 32) { P->tin[P->nt] = n; P->viteze[P->nt++] = vel; }
        int om = P->timbru ? t[35] & 3 : 0, mono = om ? om >= 2 : P->r[2558] >> 7, leg = om ? om == 3 : P->r[2559] >> 4 & 1, legat = P->nt > 1, tr = 0;
        if (!P->tobe) { tr = E->trans + (P->timbru ? S8(t[7]) : 0); }
        n = nota + tr; if (n < 0 || n > 127) continue;
        if (mono) {
            int pr = P->r[2559] >> 2 & 3, i;
            if (legat && pr < 2) for (i = 0; i < P->nt - 1; i++) if (pr == 0 ? P->tin[i] < nota : P->tin[i] > nota) break;
            if (legat && pr < 2 && i < P->nt - 1) continue;       /* prioritate jos / sus: nota nouă nu sună */
            int gasit = 0;
            if (legat && leg && !(P->r[2559] & 32)) for (i = 0; i < MAXV; i++) { Voce *v = &E->v[i]; if (v->on && v->P == P && !v->rel && !v->stinge) {
                int pf = v->o[250], pt = v->o[251]; if (P->timbru && t[36] != 255) { pt = t[36]; pf |= 1; }
                float d = (v->nota - n) * 100.f; v->baza -= d; v->nota = n; v->lasat = 0; gasit = 1;
                if (pf & 1) { v->aluneca += d; float ts = porta_timp(pt); if (!(pf & 4)) ts *= fabsf(v->aluneca) / 1200; v->pas = ts > 0 ? fabsf(v->aluneca) / (ts * SR) * BL : 1e9f; } else v->aluneca = 0;
            } }
            if (gasit) { P->ult = n; continue; }
            for (i = 0; i < MAXV; i++) { Voce *v = &E->v[i]; if (v->on && v->P == P) stinge(v, .006f); }
        } else if (P->r[2559] & 1) for (int i = 0; i < MAXV; i++) { Voce *v = &E->v[i]; if (v->on && v->P == P && v->nota == n) stinge(v, .006f); }
        int mx = P->timbru && (t[31] & 31) ? t[31] & 31 : P->r[2566] >> 3; if (P->timbru && (t[31] & 31)) mx = t[31] & 31;
        if (!mono && mx >= 1 && mx <= 16) { int cate = 0; Voce *o = 0; for (int i = 0; i < MAXV; i++) { Voce *v = &E->v[i]; if (v->on && v->P == P && !v->stinge && v->osc == 0) { cate++; if (!o || v->vechi < o->vechi) o = v; } } if (cate >= mx && o) for (int i = 0; i < MAXV; i++) if (E->v[i].on && E->v[i].P == P && E->v[i].nota == o->nota) stinge(&E->v[i], .01f); }
        porneste(E, S, P, n, vel, legat);
    }
}
static void nota_off(Motor *E, int nota) {
    for (int s = 0; s < E->nl; s++) { Scena *S = E->L[s]; for (int k = 0; k < S->np; k++) {
        Prog *P = &S->p[k]; int i, j, era = 0;
        for (i = j = 0; i < P->nt; i++) if (P->tin[i] == nota) era = 1; else { P->tin[j] = P->tin[i]; P->viteze[j++] = P->viteze[i]; }
        P->nt = j; if (!era) continue;
        int tr = P->tobe ? 0 : E->trans + (P->timbru ? S8(P->t[7]) : 0), n = nota + tr, om = P->timbru ? P->t[35] & 3 : 0, mono = om ? om >= 2 : P->r[2558] >> 7;
        if (mono && P->nt) {                                    /* se întoarce la nota care e încă ținută */
            int suna = 0; for (i = 0; i < MAXV; i++) if (E->v[i].on && E->v[i].P == P && E->v[i].nota == n && !E->v[i].stinge) suna = 1;
            if (suna) { int pr = P->r[2559] >> 2 & 3, a = P->nt - 1; if (pr < 2) for (i = 0; i < P->nt; i++) if (pr == 0 ? P->tin[i] < P->tin[a] : P->tin[i] > P->tin[a]) a = i;
                int nn = P->tin[a] + tr, leg = om ? om == 3 : P->r[2559] >> 4 & 1, ok = 0;
                if (leg && !(P->r[2559] & 32)) for (i = 0; i < MAXV; i++) { Voce *v = &E->v[i]; if (v->on && v->P == P && !v->rel && !v->stinge) { float d = (v->nota - nn) * 100.f; v->baza -= d; v->nota = nn; ok = 1; if (v->o[250] & 1) { v->aluneca += d; float ts = porta_timp(v->o[251]); if (!(v->o[250] & 4)) ts *= fabsf(v->aluneca) / 1200; v->pas = fabsf(v->aluneca) / (ts * SR) * BL; } } }
                if (!ok) { for (i = 0; i < MAXV; i++) if (E->v[i].on && E->v[i].P == P) stinge(&E->v[i], .006f); porneste(E, S, P, nn, P->viteze[a], 1); } else P->ult = nn;
                continue; } }
        int tine = (P->r[2558] & 64) && n >= P->r[2563] && n <= P->r[2564];
        int ped = E->sus && (!P->timbru || P->t[32] & 4);
        for (i = 0; i < MAXV; i++) { Voce *v = &E->v[i]; if (v->on && v->P == P && v->nota == n && !v->rel) {
            if (v->keyoff) { v->keyoff = 0; v->pau = 0; v->lasat = 2; continue; }
            if (tine) continue; if (ped) v->lasat = 1; else elibereaza(E, v); } }
    } }
}

/* un cap de citire: adaugă BL eșantioane cu pasul dp */
static int cap_citeste(Cap *h, float *out, float dp) {
    const Smp *s = h->s; const int16_t *d = s->d; int n = s->n, bu = s->z > 0 && !h->inv, i; float a = dp; int t = 0; while (t < NTAB - 1 && a > TABR[t] * 1.08f) t++;
    double p = h->p; float g = h->g;
    for (i = 0; i < BL; i++) {
        int k = (int)p; float f = (float)(p - k) * FAZE; int q = (int)f; float u = f - q; const float *A = sinc[t][q], *B_ = sinc[t][q + 1]; float y = 0;
        int j = k - (TAPS / 2 - 1);
        if (!h->inv && j >= 0 && j + TAPS <= (bu ? s->z : n)) { const int16_t *x = d + j; for (int c = 0; c < TAPS; c++) y += x[c] * (A[c] + u * (B_[c] - A[c])); }
        else for (int c = 0; c < TAPS; c++) { int m = j + c; if (bu) { if (m >= s->z) m = s->a + (m - s->z) % (s->z - s->a); } if (m < 0 || m >= n) continue; if (h->inv) m = n - 1 - m; y += d[m] * (A[c] + u * (B_[c] - A[c])); }
        out[i] += y * g; p += dp;
        if (bu) { if (p >= s->z) { p -= s->z - s->a; if (p >= s->z) p = s->a; } } else if (p >= n) { h->p = n; return 0; }
    }
    h->p = p; return 1;
}

static inline void svf(Svf *s, float *x, float g, float k, int tip) {
    float a1 = 1 / (1 + g * (g + k)), a2 = g * a1, a3 = g * a2, z1 = s->z1, z2 = s->z2;
    for (int i = 0; i < BL; i++) {
        float v3 = x[i] - z2, v1 = a1 * z1 + a2 * v3, v2 = z2 + a2 * z1 + a3 * v3; z1 = 2 * v1 - z1; z2 = 2 * v2 - z2;
        x[i] = tip == 0 ? v2 : tip == 1 ? x[i] - k * v1 - v2 : tip == 2 ? k * v1 : x[i] - k * v1;
    }
    s->z1 = z1; s->z2 = z2;
}
static inline float rez(float v) { return 1.41421f * exp2f(-lim(v, 0, 99) / 99 * 5.3f); }        /* k = 1/Q; la 0 fără accent */

static void voce_bloc(Motor *E, Voce *v) {
    Prog *P = v->P; B o = v->o, r = P->r, t = P->t; int c, i, ch = v->nc; float x[2][BL] = {{0}};
    if (v->pau > 0) { v->pau -= BL / SR; if (v->pau > 0) { if (v->lasat == 1 && !E->sus) v->on = 0; if (v->rel && !v->keyoff) v->on = 0; return; } }
    if (!v->inceput) { v->inceput = 1; eg_start(E, v, &v->pe, 2); eg_start(E, v, &v->fe, 1); eg_start(E, v, &v->ae, 0); if (v->lasat == 2) { v->lasat = 0; } }
    if (v->lasat == 1 && !E->sus) { v->lasat = 0; elibereaza(E, v); }
    lfo_pas(E, v, &v->l1, o + 202, 0); lfo_pas(E, v, &v->l2, o + 220, 0);
    v->ms1 = mixer(E, v, o + 426, &v->mst[0]); v->ms2 = mixer(E, v, o + 446, &v->mst[1]);
    eg_pas(E, v, &v->pe, 2); eg_pas(E, v, &v->fe, 1); eg_pas(E, v, &v->ae, 0);
    /* înălțimea */
    int semi = P->timbru ? t[6] : 0; semi = S8(semi); int prg = !P->timbru || semi < -24;
    float bend = E->bend, bs = prg ? (bend >= 0 ? S8(o[252]) * bend : S8(o[253]) * -bend) : semi * bend;
    if (P->timbru && !(t[32] & 16)) bs = 0;
    float js = P->timbru && !(t[32] & 32) ? 0 : E->cc[1], jm = P->timbru && !(t[32] & 64) ? 0 : E->cc[2];
    float ct = v->baza + S8(o[238]) * 1200 + S8(o[239]) * 100 + (int16_t)(o[240] | o[241] << 8) + v->det;
    float sl = S8(o[244]) * .1f; if (sl != 1) ct += (v->nota - 60) * 100 * (sl - 1);
    if (P->timbru) ct += (int16_t)(t[8] | t[9] << 8);
    ct += P->scala[(v->nota - (P->timbru ? S8(t[7]) : 0) + 1200) % 12] + bs * 100 + (P->timbru && !(t[32] & 128) ? 0 : S8(o[254]) * E->ribon * 100);
    float s1 = semi115(S8(o[248])) + js * semi115(S8(o[256])) + (o[258] ? semi115(S8(o[259])) * ams(E, v, o[258]) : 0);
    float s2 = semi115(S8(o[249])) + js * semi115(S8(o[257])) + (o[260] ? semi115(S8(o[261])) * ams(E, v, o[260]) : 0);
    ct += 100 * (v->l1.val * s1 + v->l2.val * s2 + (o[242] ? semi115(S8(o[243])) * ams(E, v, o[242]) : 0) + v->pe.v * (semi115(S8(o[245])) + (o[246] ? semi115(S8(o[247])) * ams(E, v, o[246]) : 0)));
    if (v->aluneca) { if (fabsf(v->aluneca) <= v->pas) v->aluneca = 0; else v->aluneca -= v->aluneca > 0 ? v->pas : -v->pas; ct += v->aluneca; }
    int viu = 0;
    for (i = 0; i < v->nh; i++) { float y[BL] = {0}; Cap *h = &v->h[i]; if (h->p < h->s->n) viu |= cap_citeste(h, y, exp2f((h->fix ? ct - v->baza + h->ct : ct + h->ct) / 1200) * h->s->rate / SR); for (c = 0; c < ch; c++) if (!h->c || h->c == c + 1) for (int k = 0; k < BL; k++) x[c][k] += y[k]; }
    /* filtrele */
    int rut = o[262] & 3; float vel = v->vel / 127.f;
    for (int f = 0; f < 2; f++) {
        B p = o + 268 + 26 * f; if (f && (rut == 0 || rut == 3)) break;
        if (p[0] & 128) { if (rut == 2 && f) continue; continue; }
        float egi = S8(p[14]) + S8(p[15]) * vel + S8(p[16]) * ams(E, v, o[263]);
        float l1 = S8(p[17]) + jm * S8(p[20]) + S8(p[23]) * ams(E, v, o[264]), l2 = S8(p[18]) + jm * S8(p[21]) + S8(p[24]) * ams(E, v, o[265]), lc = S8(p[19]) + jm * S8(p[22]) + S8(p[25]) * ams(E, v, o[266]);
        float fc = p[5] + v->kt * S8(p[9]) / 99.f / 5.f + egi * v->fe.v + l1 * v->l1.val + l2 * v->l2.val + lc * P->lc.val + S8(p[11]) * ams(E, v, p[10]) + S8(p[13]) * ams(E, v, p[12]);
        float q = p[6] + S8(p[8]) * ams(E, v, p[7]), g = tanf(PI * lim(taiere(fc), 12, SR * .45f) / SR), k = rez(q);
        float tr = p[1] / 99.f * lim((p[2] + S8(p[4]) * ams(E, v, p[3])) / 99.f, 0, 1); int tip = p[0] & 3;
        int trece = tip == 0 && fc > 98 && q < 3;
        if (rut == 2) { /* paralel: se adună */
            static float in[2][BL]; if (!f) { memcpy(in, x, sizeof in); memset(x, 0, sizeof x); }
            for (c = 0; c < ch; c++) { float y[BL]; for (i = 0; i < BL; i++) y[i] = in[c][i] * tr; if (!trece) svf(&v->fa[f][c], y, g, k, tip); for (i = 0; i < BL; i++) x[c][i] += y[i]; }
        } else for (c = 0; c < ch; c++) {
            for (i = 0; i < BL; i++) x[c][i] *= tr;
            if (trece) continue;
            if (rut == 3) { float kk = k * .7f < 1.8478f * .7f ? k * .8f : .7654f; svf(&v->fa[0][c], x[c], g, tip < 2 ? 1.8478f : 1.41421f, tip); svf(&v->fb[0][c], x[c], g, tip < 2 ? kk : k, tip); }
            else svf(&v->fa[f][c], x[c], g, k, tip);
        }
    }
    /* driver */
    if (!(o[361] & 128)) {
        float dr = lim((o[361] & 127) + S8(o[364]) * ams(E, v, o[363]), 0, 99) / 99, bo = lim((o[362] & 127) + S8(o[366]) * ams(E, v, o[365]), 0, 99) / 99;
        float g = 1 + 24 * dr * dr + 1.5f * dr, co = 1 / powf(g, .62f), fb = 1 - expf(-2 * PI * (90 + 160 * dr) / SR), lo = bo * 2.6f;
        for (c = 0; c < ch; c++) { float z = v->lb[c].z1, a = v->lb[c].z2; for (i = 0; i < BL; i++) { z += (x[c][i] - z) * fb; float y = (x[c][i] + lo * z) * g, w = y / (1 + .28f * fabsf(y)); x[c][i] = (.94f * w + .06f * w * fabsf(w)) * co; } v->lb[c].z1 = z; v->lb[c].z2 = a; }
    }
    /* amplificatorul */
    B a = o + 367; float vi = S8(a[1]) / 99.f, am = a[0] / 127.f; am *= am;
    am *= vi >= 0 ? 1 - vi * (1 - vel) : 1 + vi * vel;
    am *= lim(1 + S8(a[3]) / 99.f * ams(E, v, a[2]), 0, 4) * lim(1 + v->akt, 0, 2);
    am *= lim(1 + v->l1.val * lim((S8(a[4]) + S8(a[7]) * ams(E, v, a[6])) / 99.f, -1, 1), 0, 2) * lim(1 + v->l2.val * lim((S8(a[5]) + S8(a[9]) * ams(E, v, a[8])) / 99.f, -1, 1), 0, 2);
    am *= v->ae.v / sqrtf(v->unis);
    if (P->timbru) { float tv = t[5] / 127.f; am *= tv * tv; }
    float pa = v->panr >= 0 ? v->panr : ((o[419] & 127) - 64) / 126.f + .5f;
    pa += S8(o[421]) / 99.f * ams(E, v, o[420]) * .5f + v->upan; if (P->timbru && t[14]) pa += (t[14] - 64) / 126.f; pa = lim(pa, 0, 1);
    float gl = am * pan_l(pa), gr = am * pan_r(pa);
    float *OL = P->bus[v->osc][0], *OR = P->bus[v->osc][1]; P->folosit[v->osc] = 1;
    float dl = (gl - v->gL) / BL, d2 = (gr - v->gR) / BL, yl = v->gL, yr = v->gR;
    if (v->stinge) { /* oprire scurtă, fără pocnet */
        for (i = 0; i < BL; i++) { float e = lim(1 - v->oprit, 0, 1); v->oprit += v->stinge; yl += dl; yr += d2; float l = x[0][i], q = ch > 1 ? x[1][i] : l; OL[i] += l * yl * e; OR[i] += q * yr * e; }
        if (v->oprit >= 1) { v->on = 0; return; }
    } else for (i = 0; i < BL; i++) { yl += dl; yr += d2; float l = x[0][i], q = ch > 1 ? x[1][i] : l; OL[i] += l * yl; OR[i] += q * yr; }
    v->gL = gl; v->gR = gr;
    if (!viu || v->ae.st == 5 || (v->ae.st == 3 && v->ae.v <= 0 && v->rel)) v->on = 0;
    if (v->ae.st >= 3 && v->ae.v < 1e-5f) v->on = 0;
}

/* ---------------------------------------------------------------- scena: timbre -> EQ -> insert-uri -> master -> total */
static void scena_bloc(Motor *E, Scena *S, float *OL, float *OR) {
    int i, k, q; B c = S->c; float L[BL] = {0}, R[BL] = {0}, M[2][2][BL] = {{{0}}}; int fol[13] = {0}, viu = 0;
    for (k = 0; k < S->np; k++) { Prog *P = &S->p[k]; if (P->folosit[0] || P->folosit[1]) viu = 1; for (q = 0; q < 2; q++) if (P->folosit[q]) {
        float *a = P->bus[q][0], *b = P->bus[q][1]; B o = P->r + 2774 + 466 * q;
        if (P->eqda[0]) for (int e = 0; e < 3; e++) for (i = 0; i < BL; i++) { a[i] = bq(&P->eq[q][e], 0, a[i]); b[i] = bq(&P->eq[q][e], 1, b[i]); }
        if (P->eqda[0]) for (i = 0; i < BL; i++) { a[i] *= P->eqt[0]; b[i] *= P->eqt[0]; }
        int bus = (P->timbru ? P->t[29] : P->r[2565]) & 31;
        if (bus >= 1 && bus <= 12) { if (!fol[bus]) { memset(S->cu[bus], 0, sizeof S->cu[bus]); fol[bus] = 1; } for (i = 0; i < BL; i++) { S->cu[bus][0][i] += a[i]; S->cu[bus][1][i] += b[i]; } }
        else if (bus == 0) {
            float s1 = o[422] / 127.f * (P->timbru ? P->t[15] / 127.f : 1), s2 = o[423] / 127.f * (P->timbru ? P->t[16] / 127.f : 1);
            for (i = 0; i < BL; i++) { L[i] += a[i]; R[i] += b[i]; M[0][0][i] += a[i] * s1; M[0][1][i] += b[i] * s1; M[1][0][i] += a[i] * s2; M[1][1][i] += b[i] * s2; }
        }
        memset(P->bus[q], 0, sizeof P->bus[q]); P->folosit[q] = 0;
    } }
    for (k = 1; k <= 12; k++) {
        Fx *f = &S->fx[k - 1]; if (!fol[k]) { if (!f->da || S->liniste > 20 || !f->n) continue; int are = 0; for (i = 0; i < S->np; i++) { int bb = (S->p[i].timbru ? S->p[i].t[29] : S->p[i].r[2565]) & 31; if (bb == k) are = 1; } for (i = 1; i < k; i++) { B hh = c + 88 + 74 * (i - 1); if (hh[1] & 128 && (hh[2] & 15) + 0 == k) are = 1; } if (!are) continue; memset(S->cu[k], 0, sizeof S->cu[k]); }
        B h = c + 88 + 74 * (k - 1); float *a = S->cu[k][0], *b = S->cu[k][1]; if (h[0]) fx_trece(f, a, b);
        int la = (h[2] & 15) + 0;
        if (h[1] & 128 && la > k && la <= 12) { if (!fol[la]) { memset(S->cu[la], 0, sizeof S->cu[la]); fol[la] = 1; } for (i = 0; i < BL; i++) { S->cu[la][0][i] += a[i]; S->cu[la][1][i] += b[i]; } continue; }
        float p = ((h[4] & 127) - 64) / 63.f, gl = p > 0 ? 1 - p : 1, gr = p < 0 ? 1 + p : 1, s1 = h[6] / 127.f, s2 = h[7] / 127.f; if ((h[5] & 15) != 0) gl = gr = gl * ((h[5] & 15) == 13 ? 0 : 1);
        for (i = 0; i < BL; i++) { float x = a[i] * gl, y = b[i] * gr; L[i] += x; R[i] += y; M[0][0][i] += x * s1; M[0][1][i] += y * s1; M[1][0][i] += x * s2; M[1][1][i] += y * s2; }
    }
    int ord = (c[1050] & 3) == 3;              /* lanțul master: 1 -> 2 sau 2 -> 1 */
    for (int z = 0; z < 2; z++) {
        k = ord ? 1 - z : z; Fx *f = &S->fx[12 + k]; if (!c[k ? 1044 : 976] || !f->da || !f->n) continue;
        fx_trece(f, M[k][0], M[k][1]); float g = c[1048 + k] / 127.f;
        if (z == 0 && (c[1050] & 2)) { float cl = c[1051] / 127.f; for (i = 0; i < BL; i++) { M[!k][0][i] += M[k][0][i] * cl; M[!k][1][i] += M[k][1][i] * cl; } }
        for (i = 0; i < BL; i++) { L[i] += M[k][0][i] * g; R[i] += M[k][1][i] * g; }
    }
    for (k = 0; k < 2; k++) if (c[k ? 1184 : 1116]) fx_trece(&S->fx[14 + k], L, R);
    float mv = c[1188] / 127.f, v = 0; if (!S->com) mv = 1; mv *= mv;
    for (i = 0; i < BL; i++) { float a = L[i] * mv, b = R[i] * mv; if (fabsf(a) > v) v = fabsf(a); if (fabsf(b) > v) v = fabsf(b); OL[i] += a; OR[i] += b; }
    if (viu || v > 2e-5f) S->liniste = 0; else S->liniste += BL / SR;
}

static void evenimente(Motor *E) {
    while (E->rd != E->wr) {
        Ev *e = &E->q[E->rd & 1023]; int i;
        switch (e->fel) {
        case 0: if (E->cur) nota_on(E, E->cur, e->a, e->b); break;
        case 1: nota_off(E, e->a); break;
        case 2: E->cc[e->a & 127] = e->f; if (e->a == 64) E->sus = e->f > .5f; break;
        case 3: E->bend = e->f; break; case 4: E->at = e->f; break; case 5: E->ribon = e->f; break;
        case 6: E->cur = e->p; if (E->cur) { for (i = 0; i < E->nl; i++) if (E->L[i] == E->cur) break; if (i == E->nl && E->nl < 64) { E->L[E->nl++] = E->cur; } E->cur->activa = 1; E->cur->liniste = 0; } break;
        case 7: for (i = 0; i < MAXV; i++) if (E->v[i].on) stinge(&E->v[i], .01f); for (i = 0; i < E->nl; i++) for (int k = 0; k < E->L[i]->np; k++) E->L[i]->p[k].nt = 0; break;
        case 8: E->trans = e->a; break;
        case 9: for (i = 0; i < MAXV; i++) if (E->v[i].on && E->v[i].S == e->p) E->v[i].on = 0;
                for (i = 0; i < E->nl; i++) if (E->L[i] == e->p) { E->L[i] = E->L[--E->nl]; break; } if (E->cur == e->p) E->cur = 0; ((Scena *)e->p)->gata = 1; break;
        }
        __sync_synchronize(); E->rd++;
    }
}
static void bloc(Motor *E, float *L, float *R) {
    int i; memset(L, 0, BL * 4); memset(R, 0, BL * 4); evenimente(E);
    for (i = 0; i < E->nl; i++) for (int k = 0; k < E->L[i]->np; k++) { Prog *P = &E->L[i]->p[k]; Voce v; memset(&v, 0, sizeof v); v.P = P; v.S = E->L[i]; v.o = P->r + 2774; v.nota = 60; v.vel = 100; lfo_pas(E, &v, &P->lc, P->r + 2744, 1); }
    for (i = 0; i < MAXV; i++) if (E->v[i].on) voce_bloc(E, &E->v[i]);
    for (i = 0; i < E->nl; i++) { Scena *S = E->L[i]; if (S == E->cur || S->liniste < 1) scena_bloc(E, S, L, R); }
    for (i = 0; i < E->nl; i++) if (E->L[i] != E->cur && E->L[i]->liniste >= 1) { for (int k = 0; k < MAXV; k++) if (E->v[k].on && E->v[k].S == E->L[i]) E->v[k].on = 0; E->L[i--] = E->L[--E->nl]; }
    float g = E->gain * E->vol;
    for (i = 0; i < BL; i++) for (int c = 0; c < 2; c++) { float *x = c ? &R[i] : &L[i], y = *x * g, a = fabsf(y); if (!(a < 1e6f)) y = a = 0; if (a > E->varf) E->varf = a; if (a > .8f) y = (y < 0 ? -1 : 1) * (.8f + .2f * tanhf((a - .8f) / .2f)); *x = y; }
}

/* ---------------------------------------------------------------- ce cheamă aplicația */
API void *km_nou(float sr) { Motor *E = calloc(1, sizeof *E); SR = sr; tabele(); E->tempo = 120; E->vol = 1; E->gain = .36f; E->cc[11] = 1; E->cc[17] = E->cc[19] = E->cc[20] = E->cc[21] = .504f; E0 = E; return E; }
API int km_sample(Motor *E, const int16_t *d, int n, float rate, int a, int z) {
    if (E->ns == E->cap) { if (E->cap) return -1; E->cap = 60000; E->s = calloc(E->cap, sizeof(Smp)); }
    Smp *s = &E->s[E->ns]; s->d = d; s->n = n; s->rate = rate; s->a = a; s->z = z; return E->ns++;
}
API void km_sample_la(Motor *E, int k, const int16_t *d, int n, float rate, int a, int z) { Smp *s = &E->s[k]; s->d = d; s->n = n; s->rate = rate; s->a = a; s->z = z; }
API void *km_scena(const uint8_t *c, int combi) { Scena *S = calloc(1, sizeof *S); memcpy(S->c, c, 1190); S->com = 1; (void)combi; return S; }
API void km_comutatoare(Scena *S, int a, int b) { S->c[1193] = a; S->c[1194] = b; }
API int km_prog(Scena *S, const uint8_t *r, const uint8_t *t, const float *scala, int tobe) {
    if (S->np >= 16) return -1; Prog *P = &S->p[S->np]; memcpy(P->r, r, 4960); if (t) { memcpy(P->t, t, 188); P->timbru = 1; } memcpy(P->scala, scala, 48); P->tobe = tobe;
    B e = P->timbru && !(P->t[34] & 64) ? P->t + 46 : P->r + 2580; int q;
    if (!(e[0] & 128)) { float mf = 100 * powf(100, e[2] / 165.f); P->eqda[0] = 1; P->eqt[0] = (e[0] & 127) / 99.f; for (q = 0; q < 2; q++) { bq_pune(&P->eq[q][0], 1, 80, .7f, S8(e[3]) * .5f); bq_pune(&P->eq[q][1], 0, mf, .7f, S8(e[4]) * .5f); bq_pune(&P->eq[q][2], 2, 10000, .7f, S8(e[5]) * .5f); } if (!e[3] && !e[4] && !e[5] && (e[0] & 127) == 99) P->eqda[0] = 0; }
    return S->np++;
}
API void km_zone(Scena *S, int p, int osc, int z, int n, const int *k, const float *f) {     /* k: jos, sus, bază, fix, vj, vs, s, s2; f: ton, volum */
    Ms *m = &S->p[p].ms[osc][z]; m->k = calloc(n, sizeof(Zona)); m->n = n;
    for (int i = 0; i < n; i++, k += 8, f += 2) { Zona *q = &m->k[i]; q->jos = k[0]; q->sus = k[1]; q->baza = k[2]; q->fix = k[3]; q->vj = k[4]; q->vs = k[5]; q->s = k[6]; q->s2 = k[7]; q->ton = f[0]; q->vol = f[1]; }
}
API void km_fx(Scena *S, int k, int da, float wet, float trim, float lvl) { Fx *f = &S->fx[k]; f->da = da; f->wet = wet; f->trim = trim; f->lvl = lvl; }
API int km_op(Scena *S, int k, int fel, int masca, const float *p, int n) { Fx *f = &S->fx[k]; if (f->n >= 10 || n > 40) return -1; Op *o = &f->o[f->n++]; o->fel = fel; o->masca = masca; memcpy(o->p, p, n * 4); op_pregateste(o); return 0; }
API void km_octet(Scena *S, int p, int timbru, int o, int v) { if (p < S->np) (timbru ? S->p[p].t : S->p[p].r)[o] = (uint8_t)v; }
API void km_scala(Scena *S, int p, const float *s) { memcpy(S->p[p].scala, s, 48); }
API int km_ev(Motor *E, int fel, int a, int b, float f, void *p) { if (E->wr - E->rd >= 1000) return -1; Ev *e = &E->q[E->wr & 1023]; e->fel = fel; e->a = a; e->b = b; e->f = f; e->p = p; __sync_synchronize(); E->wr++; return 0; }
API int km_gata(Scena *S) { return S->gata; }
API void km_sterge_scena(Scena *S) { for (int k = 0; k < S->np; k++) for (int o = 0; o < 2; o++) for (int z = 0; z < 8; z++) free(S->p[k].ms[o][z].k); for (int k = 0; k < 16; k++) for (int o = 0; o < S->fx[k].n; o++) op_elibereaza(&S->fx[k].o[o]); free(S); }
API void km_sterge(Motor *E) { free(E->s); free(E); }
API void km_nivel(Motor *E, float vol, float tempo) { E->vol = vol; E->tempo = tempo; }
API float km_varf(Motor *E) { float v = E->varf; E->varf = 0; return v; }
API int km_voci(Motor *E) { int n = 0; for (int i = 0; i < MAXV; i++) n += E->v[i].on; return n; }
API void km_sunet(Motor *E, int n, float *L, float *R) {
#if defined(__SSE__) || defined(__x86_64__)
    unsigned cs = _mm_getcsr(); _mm_setcsr(cs | 0x8040);
#endif
    int i = 0;
    while (i < n) {
        if (!E->nrest) { bloc(E, E->rest[0], E->rest[1]); E->nrest = BL; }
        int k = BL - E->nrest; while (i < n && E->nrest) { L[i] = E->rest[0][k]; R[i] = E->rest[1][k]; i++; k++; E->nrest--; }
    }
#if defined(__SSE__) || defined(__x86_64__)
    _mm_setcsr(cs);
#endif
}
/* pentru new_fluid_audio_driver2: sunetul iese prin plăcile de sunet știute de FluidSynth */
API int km_audio(void *E, int n, int nfx, float *fx[], int nout, float *out[]) { (void)nfx; (void)fx; if (nout >= 2) km_sunet(E, n, out[0], out[1]); return 0; }

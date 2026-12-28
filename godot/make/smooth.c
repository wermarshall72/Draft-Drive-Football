/* Redraws pixel art with smooth, sharp curves at a larger size.
   smooth W H SCALE SIGMA TONE [DETAIL] < rgba > rgba
   Every new pixel asks the old ones around it (near ones count more, SIGMA is how near, in old pixels) which color they are;
   the color with the most votes wins, blended only with votes for almost the same color (TONE says how alike). So a stairstep
   becomes a curve, while an edge between two colors stays an edge. Drawn at twice the size, then halved for soft edges. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc < 6) return 1;
    int w = atoi(argv[1]), h = atoi(argv[2]);
    double scale = atof(argv[3]), sigma = atof(argv[4]), tone = atof(argv[5]), detail = argc > 6 ? atof(argv[6]) : 1;
    unsigned char *in = malloc(4 * w * h);
    if (fread(in, 4, w * h, stdin) != (size_t)(w * h)) return 2;
    /* A lone dot that stands out (a pupil, a gap between teeth) is a detail, not noise: it gets a louder vote. */
    float *loud = malloc(sizeof(float) * w * h);
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
        unsigned char *own = in + 4 * (y * w + x);
        int alike = 0, near = 0; double contrast = 0;
        for (int j = y - 1; j <= y + 1; j++) for (int i = x - 1; i <= x + 1; i++) {
            if ((i == x && j == y) || i < 0 || j < 0 || i >= w || j >= h || in[4 * (j * w + i) + 3] < 128) continue;
            double far = 0;
            for (int k = 0; k < 3; k++) far += pow(own[k] - in[4 * (j * w + i) + k], 2);
            far = sqrt(far); near++; contrast += far; alike += far < 60;
        }
        contrast = near ? contrast / near : 0;
        loud[y * w + x] = detail <= 0 || near < 8 ? 1 : alike <= 1 && contrast > 190 ? 1 + 1.7 * detail : alike <= 2 && contrast > 130 ? 1 + 0.5 * detail : 1;
    }
    int ow = lround(w * scale), oh = lround(h * scale), reach = (int)ceil(2.6 * sigma), side = 2 * reach + 2;
    float *sum = calloc(4 * (size_t)ow * oh, sizeof(float));
    static float fall[1025];  /* e to the minus 0..8 */
    for (int i = 0; i <= 1024; i++) fall[i] = exp(-i / 128.0);
    float same = 1 / (2 * tone * tone), close = 1 / (2 * sigma * sigma);
    float *c = malloc(sizeof(float) * 5 * side * side);
    for (int y = 0; y < 2 * oh; y++) for (int x = 0; x < 2 * ow; x++) {
        double px = (x + 0.5) / (2 * scale) - 0.5, py = (y + 0.5) / (2 * scale) - 0.5;
        int n = 0, x0 = (int)floor(px) - reach, y0 = (int)floor(py) - reach;
        for (int j = y0; j < y0 + side; j++) for (int i = x0; i < x0 + side; i++) {
            float d = ((i - px) * (i - px) + (j - py) * (j - py)) * close;
            if (d > 3.6) continue;
            float *one = c + 5 * n++;
            int out = i < 0 || j < 0 || i >= w || j >= h || in[4 * (j * w + i) + 3] < 128;
            for (int k = 0; k < 3; k++) one[k] = out ? 0 : in[4 * (j * w + i) + k];
            one[3] = out ? 900 : 0;  /* empty is far from every color */
            one[4] = fall[(int)(d * 128)] * (out ? 1 : loud[j * w + i]);
            if (!out && one[0] + one[1] + one[2] < 140) one[4] *= 1.12;  /* thin dark lines survive */
        }
        int flat = 1;  /* one color all round: nothing to vote on */
        for (int a = 1; a < n && flat; a++) for (int k = 0; k < 4; k++) if (fabsf(c[5 * a + k] - c[k]) > 1.5f) { flat = 0; break; }
        float best = -1; float win[4] = {0, 0, 0, 900};
        for (int a = 0; a < n; a++) {
            float *A = c + 5 * a;
            if (A[4] < 0.22f) continue;
            float score = 0, mix[3] = {0, 0, 0};
            for (int b = 0; b < n; b++) {
                float *B = c + 5 * b;
                float far = 0;
                for (int k = 0; k < 4; k++) far += (A[k] - B[k]) * (A[k] - B[k]);
                far *= same;
                if (far > 7.9f) continue;
                float vote = B[4] * fall[(int)(far * 128)];
                score += vote;
                for (int k = 0; k < 3; k++) mix[k] += vote * B[k];
            }
            if (score > best) { best = score; for (int k = 0; k < 3; k++) win[k] = mix[k] / score; win[3] = A[3]; }
            if (flat) break;
        }
        float *to = sum + 4 * ((size_t)(y / 2) * ow + x / 2);
        if (win[3] == 0) { for (int k = 0; k < 3; k++) to[k] += win[k]; to[3] += 1; }
    }
    unsigned char *res = calloc(4 * (size_t)ow * oh, 1);
    for (size_t i = 0; i < (size_t)ow * oh; i++) if (sum[4 * i + 3] > 0) {
        for (int k = 0; k < 3; k++) res[4 * i + k] = (unsigned char)(sum[4 * i + k] / sum[4 * i + 3] + 0.5);
        res[4 * i + 3] = (unsigned char)(sum[4 * i + 3] * 63.75f);
    }
    fwrite(res, 4, (size_t)ow * oh, stdout);
    return 0;
}

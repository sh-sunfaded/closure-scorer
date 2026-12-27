// (L0) 代数コアの実体(四元数)。正本は(closure_probe/quat.py)の字面であり、
// 演算順序を1つも変えない((SPEC)第3節)。(FMA)の合同はビルド旗(-ffp-contract=off)で禁じる。
#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <math.h>
#include <string.h>

#include <algorithm>
#include <vector>

namespace {

const double ZERO_NORM_FLOOR = 1e-300;

// (sum)の意味論。正本の(rungs.identity_distance)や(quat.qnorm)は(python)の(sum)で
// 浮動小数を畳む。(CPython)3.12以降の(sum)は(Neumaier)の補償和(改良(Kahan-Babuska))であり、
// 左結合の(+=)ではない((CPython)の(Python/bltinmodule.c)の(CompensatedSum)が正本)。
// 3.12未満の実行系は左結合。
struct FloatSum {
    double hi;
    double lo;

    void start(double v) {
        hi = 0.0 + v;  // (python)の 0 + 第1項(整数0との和は値そのもの)
        lo = 0.0;
    }

    void add(double x) {
#if PY_VERSION_HEX >= 0x030C0000
        double t = hi + x;
        if (fabs(hi) >= fabs(x)) {
            lo += (hi - t) + x;
        } else {
            lo += (x - t) + hi;
        }
        hi = t;
#else
        hi = hi + x;
#endif
    }

    double value() const {
#if PY_VERSION_HEX >= 0x030C0000
        // (cs_to_double): 符号と無限大の扱いは(CPython)のまま。
        if (lo != 0.0 && isfinite(lo)) {
            return hi + lo;
        }
#endif
        return hi;
    }
};

// 長さ4のシーケンスを読む。失敗時は0を返し、(python)例外を立てておく。
int read_quat(PyObject *obj, double out[4], const char *what) {
    PyObject *seq = PySequence_Fast(obj, what);
    if (seq == nullptr) {
        return 0;
    }
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    if (n != 4) {
        Py_DECREF(seq);
        PyErr_Format(PyExc_TypeError, "%s: a quaternion of length 4 is required (got %zd)", what, n);
        return 0;
    }
    PyObject **items = PySequence_Fast_ITEMS(seq);
    for (Py_ssize_t i = 0; i < 4; ++i) {
        double v = PyFloat_AsDouble(items[i]);
        if (v == -1.0 && PyErr_Occurred() != nullptr) {
            Py_DECREF(seq);
            return 0;
        }
        out[i] = v;
    }
    Py_DECREF(seq);
    return 1;
}

// (quat.qmul)の字面どおり。各成分は(python)と同じ左結合の加減。
inline void quat_mul(const double a[4], const double b[4], double o[4]) {
    o[0] = a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3];
    o[1] = a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2];
    o[2] = a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1];
    o[3] = a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0];
}

inline void quat_conj(const double q[4], double o[4]) {
    o[0] = q[0];
    o[1] = -q[1];
    o[2] = -q[2];
    o[3] = -q[3];
}

// (qnorm)は sum(c*c for c in q) の意味論で畳む。
inline double quat_norm_sq(const double q[4]) {
    FloatSum s;
    s.start(q[0] * q[0]);
    s.add(q[1] * q[1]);
    s.add(q[2] * q[2]);
    s.add(q[3] * q[3]);
    return s.value();
}

inline double quat_norm(const double q[4]) { return sqrt(quat_norm_sq(q)); }

// (qinv): 共役を(n2)で割る。逆数を掛ける形にはしない。
inline void quat_inv(const double q[4], double o[4]) {
    double n2 = quat_norm_sq(q);
    o[0] = q[0] / n2;
    o[1] = -q[1] / n2;
    o[2] = -q[2] / n2;
    o[3] = -q[3] / n2;
}

inline double quat_dist(const double a[4], const double b[4]) {
    double d[4];
    d[0] = a[0] - b[0];
    d[1] = a[1] - b[1];
    d[2] = a[2] - b[2];
    d[3] = a[3] - b[3];
    return quat_norm(d);
}

// (normalize): 零ノルムは(ValueError)。(-0.0)はそのまま通す。
int quat_normalize(double q[4]) {
    double n = quat_norm(q);
    if (n < ZERO_NORM_FLOOR) {
        PyErr_SetString(PyExc_ValueError, "zero quaternion cannot be normalized");
        return 0;
    }
    q[0] = q[0] / n;
    q[1] = q[1] / n;
    q[2] = q[2] / n;
    q[3] = q[3] / n;
    return 1;
}

PyObject *quat_to_tuple(const double q[4]) {
    return Py_BuildValue("(dddd)", q[0], q[1], q[2], q[3]);
}

PyObject *py_qmul(PyObject *, PyObject *args) {
    PyObject *oa;
    PyObject *ob;
    if (!PyArg_ParseTuple(args, "OO:qmul", &oa, &ob)) {
        return nullptr;
    }
    double a[4];
    double b[4];
    double o[4];
    if (!read_quat(oa, a, "qmul: a") || !read_quat(ob, b, "qmul: b")) {
        return nullptr;
    }
    quat_mul(a, b, o);
    return quat_to_tuple(o);
}

PyObject *py_qconj(PyObject *, PyObject *args) {
    PyObject *oq;
    if (!PyArg_ParseTuple(args, "O:qconj", &oq)) {
        return nullptr;
    }
    double q[4];
    double o[4];
    if (!read_quat(oq, q, "qconj: q")) {
        return nullptr;
    }
    quat_conj(q, o);
    return quat_to_tuple(o);
}

PyObject *py_qnorm(PyObject *, PyObject *args) {
    PyObject *oq;
    if (!PyArg_ParseTuple(args, "O:qnorm", &oq)) {
        return nullptr;
    }
    double q[4];
    if (!read_quat(oq, q, "qnorm: q")) {
        return nullptr;
    }
    return PyFloat_FromDouble(quat_norm(q));
}

PyObject *py_qinv(PyObject *, PyObject *args) {
    PyObject *oq;
    if (!PyArg_ParseTuple(args, "O:qinv", &oq)) {
        return nullptr;
    }
    double q[4];
    double o[4];
    if (!read_quat(oq, q, "qinv: q")) {
        return nullptr;
    }
    quat_inv(q, o);
    return quat_to_tuple(o);
}

PyObject *py_qdist(PyObject *, PyObject *args) {
    PyObject *oa;
    PyObject *ob;
    if (!PyArg_ParseTuple(args, "OO:qdist", &oa, &ob)) {
        return nullptr;
    }
    double a[4];
    double b[4];
    if (!read_quat(oa, a, "qdist: a") || !read_quat(ob, b, "qdist: b")) {
        return nullptr;
    }
    return PyFloat_FromDouble(quat_dist(a, b));
}

PyObject *py_normalize(PyObject *, PyObject *args) {
    PyObject *oq;
    if (!PyArg_ParseTuple(args, "O:normalize", &oq)) {
        return nullptr;
    }
    double q[4];
    if (!read_quat(oq, q, "normalize: q")) {
        return nullptr;
    }
    if (!quat_normalize(q)) {
        return nullptr;
    }
    return quat_to_tuple(q);
}

// (qmean): 成分ごとに並び順のまま(+=)し、最後に(normalize)する。空なら(ValueError)。
PyObject *py_qmean(PyObject *, PyObject *args) {
    PyObject *oqs;
    if (!PyArg_ParseTuple(args, "O:qmean", &oqs)) {
        return nullptr;
    }
    PyObject *seq = PySequence_Fast(oqs, "qmean: 四元数の並びが必要");
    if (seq == nullptr) {
        return nullptr;
    }
    double s[4] = {0.0, 0.0, 0.0, 0.0};
    Py_ssize_t count = 0;
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    PyObject **items = PySequence_Fast_ITEMS(seq);
    for (Py_ssize_t i = 0; i < n; ++i) {
        double q[4];
        if (!read_quat(items[i], q, "qmean: 要素")) {
            Py_DECREF(seq);
            return nullptr;
        }
        s[0] += q[0];
        s[1] += q[1];
        s[2] += q[2];
        s[3] += q[3];
        count += 1;
    }
    Py_DECREF(seq);
    if (count == 0) {
        PyErr_SetString(PyExc_ValueError, "the mean of an empty set is undefined");
        return nullptr;
    }
    if (!quat_normalize(s)) {
        return nullptr;
    }
    return quat_to_tuple(s);
}

// (sum)の意味論を単体で検証できるようにする((bit)同一契約の証明用の素の関数)。
PyObject *py_sum_floats(PyObject *, PyObject *args) {
    PyObject *oitems;
    if (!PyArg_ParseTuple(args, "O:sum_floats", &oitems)) {
        return nullptr;
    }
    PyObject *seq = PySequence_Fast(oitems, "sum_floats: 数の並びが必要");
    if (seq == nullptr) {
        return nullptr;
    }
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    if (n == 0) {
        Py_DECREF(seq);
        Py_RETURN_NONE;
    }
    PyObject **items = PySequence_Fast_ITEMS(seq);
    FloatSum s;
    s.start(PyFloat_AsDouble(items[0]));
    for (Py_ssize_t i = 1; i < n; ++i) {
        s.add(PyFloat_AsDouble(items[i]));
    }
    if (PyErr_Occurred() != nullptr) {
        Py_DECREF(seq);
        return nullptr;
    }
    Py_DECREF(seq);
    return PyFloat_FromDouble(s.value());
}

// ---- (L1) ゲージ写像(kappa) ----

const int MAX_LAYER_UNITS = 32;

// 隠れ(unit)は(w, c, v)の(3x4)成分((rungs._hidden_units)の並び)。
struct Unit {
    double w[4];
    double c[4];
    double v[4];
};

enum GaugeForm { FORM_AFFINE = 0, FORM_HIDDEN = 1 };

struct Gauge {
    int form;
    double A[4][4];
    double b[4];
    int n_layers;
    int layer_h[2];
    Unit units[2][MAX_LAYER_UNITS];
};

// 層1件の適用((rungs._apply_layer)の字面どおり)。成功で1、零ノルムで0((ValueError))。
int apply_units(const Unit *units, int h, const double u[4], double out[4]) {
    double s0 = 0.0;
    double s1 = 0.0;
    double s2 = 0.0;
    double s3 = 0.0;
    for (int j = 0; j < h; ++j) {
        double t[4];
        quat_mul(units[j].w, u, t);
        double r0 = t[0] + units[j].c[0];
        double r1 = t[1] + units[j].c[1];
        double r2 = t[2] + units[j].c[2];
        double r3 = t[3] + units[j].c[3];
        // (ReLU)のクランプは正本の比較のまま((fmax)は使わない。(-0.0)は素通し)。
        if (r0 < 0.0) {
            r0 = 0.0;
        }
        if (r1 < 0.0) {
            r1 = 0.0;
        }
        if (r2 < 0.0) {
            r2 = 0.0;
        }
        if (r3 < 0.0) {
            r3 = 0.0;
        }
        const double r[4] = {r0, r1, r2, r3};
        double q[4];
        quat_mul(units[j].v, r, q);
        s0 += q[0];
        s1 += q[1];
        s2 += q[2];
        s3 += q[3];
    }
    double s[4] = {s0, s1, s2, s3};
    if (!quat_normalize(s)) {
        return 0;
    }
    out[0] = s[0];
    out[1] = s[1];
    out[2] = s[2];
    out[3] = s[3];
    return 1;
}

// ゲージ写像の適用。成功で1、零ノルムで0((ValueError))。
int gauge_apply(const Gauge *g, const double u[4], double out[4]) {
    if (g->form == FORM_AFFINE) {
        for (int i = 0; i < 4; ++i) {
            out[i] = g->A[i][0] * u[0] + g->A[i][1] * u[1] + g->A[i][2] * u[2] + g->A[i][3] * u[3] + g->b[i];
        }
        return quat_normalize(out);
    }
    double cur[4] = {u[0], u[1], u[2], u[3]};
    for (int li = 0; li < g->n_layers; ++li) {
        double next[4];
        if (!apply_units(g->units[li], g->layer_h[li], cur, next)) {
            return 0;
        }
        cur[0] = next[0];
        cur[1] = next[1];
        cur[2] = next[2];
        cur[3] = next[3];
    }
    out[0] = cur[0];
    out[1] = cur[1];
    out[2] = cur[2];
    out[3] = cur[3];
    return 1;
}

// パラメータからゲージ写像を組む。成功で1、形状の不一致で0((ValueError))。
int gauge_build(Gauge *g, int form, const int *layer_h, int n_layers, const double *params, Py_ssize_t n_params) {
    g->form = form;
    g->n_layers = 0;
    if (form == FORM_AFFINE) {
        if (layer_h != nullptr || n_layers != 0 ||
            (n_params != 12 && n_params != 14 && n_params != 18 && n_params != 20)) {
            PyErr_Format(PyExc_ValueError,
                         "affine gauge: invalid number of parameters (%zd, expected 12, 14, 18, or 20)",
                         n_params);
            return 0;
        }
        // 補間段は(affine20)の先頭(prefix)だけを受け、残りを恒等の尾部で補う。
        // 供給された成分だけを上書きする。(affine20)では全成分を上書きするので、
        // 従来の値と演算順序は変わらない。
        for (int i = 0; i < 4; ++i) {
            for (int j = 0; j < 4; ++j) {
                g->A[i][j] = i == j ? 1.0 : 0.0;
            }
            g->b[i] = 0.0;
        }
        for (Py_ssize_t k = 0; k < n_params; ++k) {
            if (k < 16) {
                g->A[k / 4][k % 4] = params[k];
            } else {
                g->b[k - 16] = params[k];
            }
        }
        return 1;
    }
    if (form != FORM_HIDDEN) {
        PyErr_SetString(PyExc_ValueError, "unknown gauge form");
        return 0;
    }
    Py_ssize_t need = 0;
    for (int li = 0; li < n_layers; ++li) {
        if (layer_h[li] < 1 || layer_h[li] > MAX_LAYER_UNITS) {
            PyErr_Format(PyExc_ValueError, "hidden gauge: layer width out of range (%d)", layer_h[li]);
            return 0;
        }
        need += 12 * static_cast<Py_ssize_t>(layer_h[li]);
    }
    if (need != n_params) {
        PyErr_Format(PyExc_ValueError, "hidden gauge: invalid number of parameters (%zd, expected %zd)", n_params, need);
        return 0;
    }
    g->n_layers = n_layers;
    Py_ssize_t base = 0;
    for (int li = 0; li < n_layers; ++li) {
        int h = layer_h[li];
        g->layer_h[li] = h;
        for (int j = 0; j < h; ++j) {
            Unit *un = &g->units[li][j];
            const double *p = params + base + 12 * j;
            for (int k = 0; k < 4; ++k) {
                un->w[k] = p[k];
                un->c[k] = p[4 + k];
                un->v[k] = p[8 + k];
            }
        }
        base += 12 * static_cast<Py_ssize_t>(h);
    }
    return 1;
}

// 様式の文字列を解釈する。未知は(ValueError)。
int parse_form(const char *form) {
    if (strcmp(form, "affine") == 0) {
        return FORM_AFFINE;
    }
    if (strcmp(form, "hidden") == 0) {
        return FORM_HIDDEN;
    }
    PyErr_Format(PyExc_ValueError, "unknown gauge form: %s", form);
    return -1;
}

// 層幅の並びを読む。成功で1。
int parse_layers(PyObject *olayers, int layer_h[2], int *n_layers) {
    PyObject *seq = PySequence_Fast(olayers, "層幅の並びが必要");
    if (seq == nullptr) {
        return 0;
    }
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    if (n > 2) {
        Py_DECREF(seq);
        PyErr_Format(PyExc_ValueError, "too many layers (%zd, at most 2)", n);
        return 0;
    }
    PyObject **items = PySequence_Fast_ITEMS(seq);
    for (Py_ssize_t i = 0; i < n; ++i) {
        long v = PyLong_AsLong(items[i]);
        if (v == -1 && PyErr_Occurred() != nullptr) {
            Py_DECREF(seq);
            return 0;
        }
        layer_h[i] = static_cast<int>(v);
    }
    Py_DECREF(seq);
    *n_layers = static_cast<int>(n);
    return 1;
}

// 数の並びを読む((std::vector)に展開)。
int parse_doubles(PyObject *oobj, std::vector<double> &out, const char *what) {
    PyObject *seq = PySequence_Fast(oobj, what);
    if (seq == nullptr) {
        return 0;
    }
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    out.resize(static_cast<size_t>(n));
    PyObject **items = PySequence_Fast_ITEMS(seq);
    for (Py_ssize_t i = 0; i < n; ++i) {
        double v = PyFloat_AsDouble(items[i]);
        if (v == -1.0 && PyErr_Occurred() != nullptr) {
            Py_DECREF(seq);
            return 0;
        }
        out[static_cast<size_t>(i)] = v;
    }
    Py_DECREF(seq);
    return 1;
}

PyObject *py_kappa_eval(PyObject *, PyObject *args) {
    const char *form;
    PyObject *olayers;
    PyObject *oparams;
    PyObject *ou;
    if (!PyArg_ParseTuple(args, "sOOO:kappa_eval", &form, &olayers, &oparams, &ou)) {
        return nullptr;
    }
    int form_id = parse_form(form);
    if (form_id < 0) {
        return nullptr;
    }
    int layer_h[2] = {0, 0};
    int n_layers = 0;
    if (!parse_layers(olayers, layer_h, &n_layers)) {
        return nullptr;
    }
    std::vector<double> params;
    if (!parse_doubles(oparams, params, "kappa_eval: パラメータの並びが必要")) {
        return nullptr;
    }
    double u[4];
    if (!read_quat(ou, u, "kappa_eval: u")) {
        return nullptr;
    }
    Gauge g;
    if (!gauge_build(&g, form_id, form_id == FORM_AFFINE ? nullptr : layer_h, form_id == FORM_AFFINE ? 0 : n_layers,
                     params.data(), static_cast<Py_ssize_t>(params.size()))) {
        return nullptr;
    }
    double out[4];
    if (!gauge_apply(&g, u, out)) {
        return nullptr;
    }
    return quat_to_tuple(out);
}

// ---- (L0)(L1) スコア部品(一貫性・較正比・中央値・恒等距離) ----

const double EPS = 1e-9;
const double UNIT_QUAT[4] = {1.0, 0.0, 0.0, 0.0};

// (statistics.median)の意味論: 昇順ソートし、奇数個は中央、偶数個は中央2要素の((a+b)/2)。
// (quickselect)は順序が変わるので使わない。
double median_sorted(const double *v, Py_ssize_t n) {
    if (n % 2 == 1) {
        return v[n / 2];
    }
    Py_ssize_t i = n / 2;
    return (v[i - 1] + v[i]) / 2.0;
}

// 四元数の並び(4成分の組)を平坦に読む。
int read_quats_flat(PyObject *oobj, std::vector<double> &out, Py_ssize_t *n_out, const char *what) {
    PyObject *seq = PySequence_Fast(oobj, what);
    if (seq == nullptr) {
        return 0;
    }
    Py_ssize_t n = PySequence_Fast_GET_SIZE(seq);
    out.resize(static_cast<size_t>(4 * n));
    PyObject **items = PySequence_Fast_ITEMS(seq);
    for (Py_ssize_t i = 0; i < n; ++i) {
        double q[4];
        if (!read_quat(items[i], q, what)) {
            Py_DECREF(seq);
            return 0;
        }
        out[static_cast<size_t>(4 * i) + 0] = q[0];
        out[static_cast<size_t>(4 * i) + 1] = q[1];
        out[static_cast<size_t>(4 * i) + 2] = q[2];
        out[static_cast<size_t>(4 * i) + 3] = q[3];
    }
    Py_DECREF(seq);
    *n_out = n;
    return 1;
}

// (qmean)の蓄積((+=)の左結合)と(normalize)。成功で1。
int mean_of_quats(const double *flat, Py_ssize_t n, double out[4]) {
    if (n == 0) {
        PyErr_SetString(PyExc_ValueError, "the mean of an empty set is undefined");
        return 0;
    }
    double s[4] = {0.0, 0.0, 0.0, 0.0};
    for (Py_ssize_t i = 0; i < n; ++i) {
        s[0] += flat[4 * i + 0];
        s[1] += flat[4 * i + 1];
        s[2] += flat[4 * i + 2];
        s[3] += flat[4 * i + 3];
    }
    if (!quat_normalize(s)) {
        return 0;
    }
    out[0] = s[0];
    out[1] = s[1];
    out[2] = s[2];
    out[3] = s[3];
    return 1;
}

// (capacity._consistency_of): (disp / (qdist(t, E) + EPS))。
int consistency_of_flat(const double *flat, Py_ssize_t n, double *out) {
    double t[4];
    if (!mean_of_quats(flat, n, t)) {
        return 0;
    }
    std::vector<double> dists(static_cast<size_t>(n));
    for (Py_ssize_t i = 0; i < n; ++i) {
        dists[static_cast<size_t>(i)] = quat_dist(flat + 4 * i, t);
    }
    std::sort(dists.begin(), dists.end());
    double disp = median_sorted(dists.data(), n);
    *out = disp / (quat_dist(t, UNIT_QUAT) + EPS);
    return 1;
}

// (capacity._nontriv_ratio): (qdist(t, E) / (2.0*sin(theta/4.0) + EPS))。
// 分母は掃引角ごとに1回だけ計算して使い回せる(値は毎回同一なので順序の影響を受けない)。
double calib_denom(double theta) { return 2.0 * sin(theta / 4.0) + EPS; }

int nontriv_ratio_of_flat(const double *flat, Py_ssize_t n, double theta, double *out) {
    double t[4];
    if (!mean_of_quats(flat, n, t)) {
        return 0;
    }
    *out = quat_dist(t, UNIT_QUAT) / calib_denom(theta);
    return 1;
}

// (rungs.identity_distance): sqrt(sum((p-q)*(p-q)))。和は(sum)の意味論。
double identity_distance_flat(const double *params, const double *identity, Py_ssize_t n) {
    FloatSum s;
    double first = (params[0] - identity[0]) * (params[0] - identity[0]);
    s.start(first);
    for (Py_ssize_t i = 1; i < n; ++i) {
        s.add((params[i] - identity[i]) * (params[i] - identity[i]));
    }
    return sqrt(s.value());
}

PyObject *py_median(PyObject *, PyObject *args) {
    PyObject *oitems;
    if (!PyArg_ParseTuple(args, "O:median", &oitems)) {
        return nullptr;
    }
    std::vector<double> v;
    if (!parse_doubles(oitems, v, "median: a sequence of numbers is required")) {
        return nullptr;
    }
    if (v.empty()) {
        PyErr_SetString(PyExc_ValueError, "median of an empty sequence");
        return nullptr;
    }
    std::sort(v.begin(), v.end());
    return PyFloat_FromDouble(median_sorted(v.data(), static_cast<Py_ssize_t>(v.size())));
}

PyObject *py_consistency_of(PyObject *, PyObject *args) {
    PyObject *odeltas;
    if (!PyArg_ParseTuple(args, "O:consistency_of", &odeltas)) {
        return nullptr;
    }
    std::vector<double> flat;
    Py_ssize_t n = 0;
    if (!read_quats_flat(odeltas, flat, &n, "consistency_of: a sequence of quaternions is required")) {
        return nullptr;
    }
    double out = 0.0;
    if (!consistency_of_flat(flat.data(), n, &out)) {
        return nullptr;
    }
    return PyFloat_FromDouble(out);
}

PyObject *py_nontriv_ratio(PyObject *, PyObject *args) {
    PyObject *odeltas;
    double theta;
    if (!PyArg_ParseTuple(args, "Od:nontriv_ratio", &odeltas, &theta)) {
        return nullptr;
    }
    std::vector<double> flat;
    Py_ssize_t n = 0;
    if (!read_quats_flat(odeltas, flat, &n, "nontriv_ratio: a sequence of quaternions is required")) {
        return nullptr;
    }
    double out = 0.0;
    if (!nontriv_ratio_of_flat(flat.data(), n, theta, &out)) {
        return nullptr;
    }
    return PyFloat_FromDouble(out);
}

PyObject *py_calib_denom(PyObject *, PyObject *args) {
    double theta;
    if (!PyArg_ParseTuple(args, "d:calib_denom", &theta)) {
        return nullptr;
    }
    return PyFloat_FromDouble(calib_denom(theta));
}

PyObject *py_identity_distance(PyObject *, PyObject *args) {
    PyObject *oparams;
    PyObject *oidentity;
    if (!PyArg_ParseTuple(args, "OO:identity_distance", &oparams, &oidentity)) {
        return nullptr;
    }
    std::vector<double> params;
    std::vector<double> identity;
    if (!parse_doubles(oparams, params, "identity_distance: params")) {
        return nullptr;
    }
    if (!parse_doubles(oidentity, identity, "identity_distance: identity")) {
        return nullptr;
    }
    if (params.size() != identity.size() || params.empty()) {
        PyErr_Format(PyExc_ValueError, "identity_distance: length mismatch (%zu vs %zu)", params.size(),
                     identity.size());
        return nullptr;
    }
    return PyFloat_FromDouble(
        identity_distance_flat(params.data(), identity.data(), static_cast<Py_ssize_t>(params.size())));
}

// ---- (L2) スコア評価器(キャッシュ保持・反復呼び出し) ----

// 較正比ガードの下限(凍結定数)。(L2)のピン留めと同じ値であることをテストで突き合わせる。
const double NONTRIVIAL_RATIO_FLOOR = 0.05;

// 群(gamma)1件分の一貫性と較正比。中心(t)は1回だけ求め、両方に同じ(bit)を使う。
int group_values(const double *flat, Py_ssize_t n, double theta, double *cons, double *ratio) {
    double t[4];
    if (!mean_of_quats(flat, n, t)) {
        return 0;
    }
    std::vector<double> dists(static_cast<size_t>(n));
    for (Py_ssize_t i = 0; i < n; ++i) {
        dists[static_cast<size_t>(i)] = quat_dist(flat + 4 * i, t);
    }
    std::sort(dists.begin(), dists.end());
    double disp = median_sorted(dists.data(), n);
    double radius = quat_dist(t, UNIT_QUAT);
    *cons = disp / (radius + EPS);
    *ratio = radius / calib_denom(theta);
    return 1;
}

// ゲージ評価器。キャッシュを平坦な倍精度列として保持し、1提案ごとに(score)を呼ぶ。
typedef struct {
    PyObject_HEAD
    int form;
    int n_layers;
    int layer_h[2];
    Py_ssize_t n_params;
    double *identity;
    int n_thetas;
    double *thetas;
    Py_ssize_t *n_gammas;
    Py_ssize_t n_pairs;
    double lam;
    Py_buffer pairs;
    int has_pairs;
    double *deltas;
    double *cons_vals;
    double *ratio_vals;
    Py_ssize_t aborts;
} ScorerObject;

void scorer_dealloc(ScorerObject *self) {
    if (self->has_pairs) {
        PyBuffer_Release(&self->pairs);
        self->has_pairs = 0;
    }
    free(self->identity);
    free(self->thetas);
    free(self->n_gammas);
    free(self->deltas);
    free(self->cons_vals);
    free(self->ratio_vals);
    Py_TYPE(self)->tp_free(reinterpret_cast<PyObject *>(self));
}

int scorer_init(ScorerObject *self, PyObject *args, PyObject *kwds) {
    static const char *keys[] = {"form", "layers", "lam", "thetas", "n_gammas",
                                "n_pairs", "pairs", "identity", nullptr};
    const char *form = nullptr;
    PyObject *olayers = nullptr;
    double lam = 0.0;
    PyObject *otheta = nullptr;
    PyObject *ongammas = nullptr;
    Py_ssize_t n_pairs = 0;
    PyObject *opairs = nullptr;
    PyObject *oidentity = nullptr;
    if (!PyArg_ParseTupleAndKeywords(args, kwds, "sOdOOnOO:Scorer", const_cast<char **>(keys), &form, &olayers,
                                     &lam, &otheta, &ongammas, &n_pairs, &opairs, &oidentity)) {
        return -1;
    }
    int form_id = parse_form(form);
    if (form_id < 0) {
        return -1;
    }
    int layer_h[2] = {0, 0};
    int n_layers = 0;
    if (!parse_layers(olayers, layer_h, &n_layers)) {
        return -1;
    }
    std::vector<double> identity;
    if (!parse_doubles(oidentity, identity, "identity")) {
        return -1;
    }
    // 形状の検証は恒等パラメータが組めるかで行う。
    Gauge probe;
    if (!gauge_build(&probe, form_id, form_id == FORM_AFFINE ? nullptr : layer_h,
                     form_id == FORM_AFFINE ? 0 : n_layers, identity.data(),
                     static_cast<Py_ssize_t>(identity.size()))) {
        return -1;
    }
    std::vector<double> thetas;
    if (!parse_doubles(otheta, thetas, "thetas")) {
        return -1;
    }
    PyObject *seq = PySequence_Fast(ongammas, "n_gammas");
    if (seq == nullptr) {
        return -1;
    }
    Py_ssize_t n_thetas = PySequence_Fast_GET_SIZE(seq);
    if (n_thetas <= 0 || n_thetas != static_cast<Py_ssize_t>(thetas.size())) {
        Py_DECREF(seq);
        PyErr_SetString(PyExc_ValueError, "Scorer: thetas and n_gammas must be non-empty and of equal length");
        return -1;
    }
    std::vector<Py_ssize_t> n_gammas(static_cast<size_t>(n_thetas));
    Py_ssize_t max_gammas = 0;
    Py_ssize_t total_groups = 0;
    PyObject **items = PySequence_Fast_ITEMS(seq);
    for (Py_ssize_t i = 0; i < n_thetas; ++i) {
        Py_ssize_t ng = PyLong_AsSsize_t(items[i]);
        if (ng == -1 && PyErr_Occurred() != nullptr) {
            Py_DECREF(seq);
            return -1;
        }
        if (ng <= 0) {
            Py_DECREF(seq);
            PyErr_SetString(PyExc_ValueError, "Scorer: n_gammas must be positive");
            return -1;
        }
        n_gammas[static_cast<size_t>(i)] = ng;
        total_groups += ng;
        max_gammas = ng > max_gammas ? ng : max_gammas;
    }
    Py_DECREF(seq);
    if (n_pairs <= 0) {
        PyErr_SetString(PyExc_ValueError, "Scorer: n_pairs must be positive");
        return -1;
    }
    if (PyObject_GetBuffer(opairs, &self->pairs, PyBUF_SIMPLE) < 0) {
        return -1;
    }
    self->has_pairs = 1;
    Py_ssize_t need = total_groups * n_pairs * 8 * static_cast<Py_ssize_t>(sizeof(double));
    if (self->pairs.len != need) {
        PyErr_Format(PyExc_ValueError, "Scorer: cache buffer size %zd does not match %zd", self->pairs.len, need);
        return -1;
    }
    self->form = form_id;
    self->n_layers = n_layers;
    self->layer_h[0] = layer_h[0];
    self->layer_h[1] = layer_h[1];
    self->n_params = static_cast<Py_ssize_t>(identity.size());
    self->n_thetas = static_cast<int>(n_thetas);
    self->n_pairs = n_pairs;
    self->lam = lam;
    self->identity = static_cast<double *>(malloc(sizeof(double) * identity.size()));
    self->thetas = static_cast<double *>(malloc(sizeof(double) * thetas.size()));
    self->n_gammas = static_cast<Py_ssize_t *>(malloc(sizeof(Py_ssize_t) * n_gammas.size()));
    self->deltas = static_cast<double *>(malloc(sizeof(double) * 4 * static_cast<size_t>(n_pairs)));
    self->cons_vals = static_cast<double *>(malloc(sizeof(double) * static_cast<size_t>(max_gammas)));
    self->ratio_vals = static_cast<double *>(malloc(sizeof(double) * static_cast<size_t>(max_gammas)));
    if (self->identity == nullptr || self->thetas == nullptr || self->n_gammas == nullptr ||
        self->deltas == nullptr || self->cons_vals == nullptr || self->ratio_vals == nullptr) {
        PyErr_NoMemory();
        return -1;
    }
    for (size_t i = 0; i < identity.size(); ++i) {
        self->identity[i] = identity[i];
    }
    for (size_t i = 0; i < thetas.size(); ++i) {
        self->thetas[i] = thetas[i];
    }
    for (size_t i = 0; i < n_gammas.size(); ++i) {
        self->n_gammas[i] = n_gammas[i];
    }
    return 0;
}

// スコア計算の本体。(early)が1のときだけ(SPEC)第4節の2条件で打ち切る。
// (early)=0は常に完全な3値((score, cons_max, ratio_min))を返す。
PyObject *scorer_compute(ScorerObject *self, PyObject *oparams, int early, double best) {
    std::vector<double> params;
    if (!parse_doubles(oparams, params, "score: params")) {
        return nullptr;
    }
    if (static_cast<Py_ssize_t>(params.size()) != self->n_params) {
        PyErr_Format(PyExc_ValueError, "score: invalid number of parameters (%zu, expected %zd)", params.size(),
                     self->n_params);
        return nullptr;
    }
    Gauge g;
    if (!gauge_build(&g, self->form, self->form == FORM_AFFINE ? nullptr : self->layer_h,
                     self->form == FORM_AFFINE ? 0 : self->n_layers, params.data(), self->n_params)) {
        return nullptr;
    }
    const double pen = identity_distance_flat(params.data(), self->identity, self->n_params);
    double cons_max = 0.0;
    double ratio_min = INFINITY;
    const double *ptr = static_cast<const double *>(self->pairs.buf);
    for (int ti = 0; ti < self->n_thetas; ++ti) {
        const Py_ssize_t ng = self->n_gammas[ti];
        for (Py_ssize_t gi = 0; gi < ng; ++gi) {
            for (Py_ssize_t pi = 0; pi < self->n_pairs; ++pi) {
                double k1[4];
                double k2[4];
                double iv[4];
                if (!gauge_apply(&g, ptr, k1) || !gauge_apply(&g, ptr + 4, k2)) {
                    return nullptr;
                }
                quat_inv(k2, iv);
                quat_mul(k1, iv, self->deltas + 4 * pi);
                ptr += 8;
            }
            if (!group_values(self->deltas, self->n_pairs, self->thetas[ti], &self->cons_vals[gi],
                              &self->ratio_vals[gi])) {
                return nullptr;
            }
        }
        std::sort(self->cons_vals, self->cons_vals + ng);
        std::sort(self->ratio_vals, self->ratio_vals + ng);
        const double cons = median_sorted(self->cons_vals, ng);
        const double ratio = median_sorted(self->ratio_vals, ng);
        cons_max = cons > cons_max ? cons : cons_max;
        ratio_min = ratio < ratio_min ? ratio : ratio_min;
        // 早期棄却(案(A))。(SPEC)第4節の2条件を順に判定する。
        // (1) 暫定の(ratio_min)が下限未満 → ガード判定は変わらない。
        // (2) 暫定の(cons_max + lam*penalty)が(best)以上 → 受理判定は変わらない。
        if (early) {
            if (ratio_min < NONTRIVIAL_RATIO_FLOOR) {
                self->aborts += 1;
                return Py_BuildValue("(ddd)", INFINITY, cons_max, ratio_min);
            }
            const double partial = cons_max + self->lam * pen;
            if (partial >= best) {
                self->aborts += 1;
                return Py_BuildValue("(ddd)", partial, cons_max, ratio_min);
            }
        }
    }
    const double score = ratio_min < NONTRIVIAL_RATIO_FLOOR ? INFINITY : cons_max + self->lam * pen;
    return Py_BuildValue("(ddd)", score, cons_max, ratio_min);
}

// (score): 常に完全な3値を返す(早期棄却をしない)。黄金検収の照合対象。
PyObject *scorer_score(ScorerObject *self, PyObject *args) {
    PyObject *oparams;
    if (!PyArg_ParseTuple(args, "O:score", &oparams)) {
        return nullptr;
    }
    return scorer_compute(self, oparams, 0, INFINITY);
}

// (decide): 受理判定のための入口。(best)を下回る見込みが立った時点で打ち切る。
PyObject *scorer_decide(ScorerObject *self, PyObject *args) {
    PyObject *oparams;
    double best;
    if (!PyArg_ParseTuple(args, "Od:decide", &oparams, &best)) {
        return nullptr;
    }
    return scorer_compute(self, oparams, 1, best);
}

// 打ち切りが起きた回数(検査の観察点。値の意味論には関与しない)。
PyObject *scorer_aborts(ScorerObject *self, PyObject *) {
    return PyLong_FromSsize_t(self->aborts);
}

PyMethodDef scorer_methods[] = {
    {"score", reinterpret_cast<PyCFunction>(scorer_score), METH_VARARGS,
     "score(params) -> (score, cons_max, ratio_min)(常に完全な3値)"},
    {"decide", reinterpret_cast<PyCFunction>(scorer_decide), METH_VARARGS,
     "decide(params, best) -> (score, cons_max, ratio_min)(早期棄却あり)"},
    {"aborts", reinterpret_cast<PyCFunction>(scorer_aborts), METH_NOARGS, "早期棄却が起きた回数。"},
    {nullptr, nullptr, 0, nullptr},
};

PyType_Slot scorer_slots[] = {
    {Py_tp_init, reinterpret_cast<void *>(scorer_init)},
    {Py_tp_dealloc, reinterpret_cast<void *>(scorer_dealloc)},
    {Py_tp_methods, reinterpret_cast<void *>(scorer_methods)},
    {0, nullptr},
};

PyType_Spec scorer_spec = {
    "closure_scorer._core.Scorer",
    sizeof(ScorerObject),
    0,
    Py_TPFLAGS_DEFAULT,
    scorer_slots,
};

PyObject *py_ratio_floor(PyObject *, PyObject *) {
    return PyFloat_FromDouble(NONTRIVIAL_RATIO_FLOOR);
}

PyMethodDef module_methods[] = {
    {"qmul", py_qmul, METH_VARARGS, "(quat.qmul)の(bit)同一実装。"},
    {"ratio_floor", py_ratio_floor, METH_NOARGS, "較正比ガードの下限((_core)の凍結定数)。"},
    {"qconj", py_qconj, METH_VARARGS, "(quat.qconj)の(bit)同一実装。"},
    {"qnorm", py_qnorm, METH_VARARGS, "(quat.qnorm)の(bit)同一実装。"},
    {"qinv", py_qinv, METH_VARARGS, "(quat.qinv)の(bit)同一実装。"},
    {"qdist", py_qdist, METH_VARARGS, "(quat.qdist)の(bit)同一実装。"},
    {"normalize", py_normalize, METH_VARARGS, "(quat.normalize)の(bit)同一実装。"},
    {"qmean", py_qmean, METH_VARARGS, "(quat.qmean)の(bit)同一実装。"},
    {"sum_floats", py_sum_floats, METH_VARARGS, "(sum)の浮動小数の畳み込みの(bit)同一実装。"},
    {"kappa_eval", py_kappa_eval, METH_VARARGS, "ゲージ写像(kappa)の評価((L1)・(bit)同一)。"},
    {"median", py_median, METH_VARARGS, "(statistics.median)の意味論の中央値。"},
    {"consistency_of", py_consistency_of, METH_VARARGS, "(capacity._consistency_of)の(bit)同一実装。"},
    {"nontriv_ratio", py_nontriv_ratio, METH_VARARGS, "(capacity._nontriv_ratio)の(bit)同一実装。"},
    {"calib_denom", py_calib_denom, METH_VARARGS, "較正比の分母(掃引角ごとに1回だけ計算する)。"},
    {"identity_distance", py_identity_distance, METH_VARARGS, "(rungs.identity_distance)の(bit)同一実装。"},
    {nullptr, nullptr, 0, nullptr},
};

PyModuleDef module_def = {
    PyModuleDef_HEAD_INIT,
    "closure_scorer._core",
    "(L0)(L1)の(C++)本体((bit)同一契約)。",
    -1,
    module_methods,
    nullptr,
    nullptr,
    nullptr,
    nullptr,
};

}  // namespace

PyMODINIT_FUNC PyInit__core(void) {
    PyObject *module = PyModule_Create(&module_def);
    if (module == nullptr) {
        return nullptr;
    }
    PyObject *scorer = PyType_FromSpec(&scorer_spec);
    if (scorer == nullptr) {
        Py_DECREF(module);
        return nullptr;
    }
    if (PyModule_AddObject(module, "Scorer", scorer) < 0) {
        Py_DECREF(scorer);
        Py_DECREF(module);
        return nullptr;
    }
    return module;
}


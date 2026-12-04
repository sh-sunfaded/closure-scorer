// (L0) 代数コアの実体(四元数)。正本は(nichika/quat.py)の字面であり、
// 演算順序を1つも変えない((SPEC)第3節)。(FMA)の合同はビルド旗(-ffp-contract=off)で禁じる。
#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <math.h>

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
        PyErr_Format(PyExc_TypeError, "%s: 長さ4の四元数が必要(受領 %zd)", what, n);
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
        PyErr_SetString(PyExc_ValueError, "零四元数は正規化できない");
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
        PyErr_SetString(PyExc_ValueError, "空集合の平均は定義されない");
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

PyMethodDef module_methods[] = {
    {"qmul", py_qmul, METH_VARARGS, "(quat.qmul)の(bit)同一実装。"},
    {"qconj", py_qconj, METH_VARARGS, "(quat.qconj)の(bit)同一実装。"},
    {"qnorm", py_qnorm, METH_VARARGS, "(quat.qnorm)の(bit)同一実装。"},
    {"qinv", py_qinv, METH_VARARGS, "(quat.qinv)の(bit)同一実装。"},
    {"qdist", py_qdist, METH_VARARGS, "(quat.qdist)の(bit)同一実装。"},
    {"normalize", py_normalize, METH_VARARGS, "(quat.normalize)の(bit)同一実装。"},
    {"qmean", py_qmean, METH_VARARGS, "(quat.qmean)の(bit)同一実装。"},
    {"sum_floats", py_sum_floats, METH_VARARGS, "(sum)の浮動小数の畳み込みの(bit)同一実装。"},
    {nullptr, nullptr, 0, nullptr},
};

PyModuleDef module_def = {
    PyModuleDef_HEAD_INIT,
    "nichika_scorer._core",
    "(L0)(L1)の(C++)本体((bit)同一契約)。",
    -1,
    module_methods,
    nullptr,
    nullptr,
    nullptr,
    nullptr,
};

}  // namespace

PyMODINIT_FUNC PyInit__core(void) { return PyModule_Create(&module_def); }

// Exact uint8 Life stencil, with a prevalidated one-cell halo. No floating point.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <cstdint>
#if defined(__SSE2__) || defined(_M_X64)
#include <emmintrin.h>
#define AL_SIMD 1
#else
#define AL_SIMD 0
#endif

static PyObject* stencil(PyObject*, PyObject* args) {
    Py_buffer src{}, dst{};
    int h, w, birth, survive, simd;
    if (!PyArg_ParseTuple(args, "y*w*iiiii", &src, &dst, &h, &w, &birth, &survive, &simd)) return nullptr;
    if (h < 3 || h > 1024 || w < 3 || w > 1024 || birth < 0 || birth > 511 ||
        survive < 0 || survive > 511 || src.len != (h+2)*(w+2) || dst.len != h*w) {
        PyBuffer_Release(&src); PyBuffer_Release(&dst);
        PyErr_SetString(PyExc_ValueError, "invalid native stencil buffers or rules"); return nullptr;
    }
    const auto* a = static_cast<const uint8_t*>(src.buf);
    auto* out = static_cast<uint8_t*>(dst.buf);
    // Reject overlapping buffers and non-binary data even for direct callers.
    const auto sa = reinterpret_cast<uintptr_t>(a), da = reinterpret_cast<uintptr_t>(out);
    if ((sa <= da && da-sa < static_cast<uintptr_t>(src.len)) ||
        (da <= sa && sa-da < static_cast<uintptr_t>(dst.len))) {
        PyBuffer_Release(&src); PyBuffer_Release(&dst);
        PyErr_SetString(PyExc_ValueError, "overlapping stencil buffers"); return nullptr;
    }
    for (Py_ssize_t i=0; i<src.len; ++i) if (a[i]>1) {
        PyBuffer_Release(&src); PyBuffer_Release(&dst);
        PyErr_SetString(PyExc_ValueError, "non-binary halo"); return nullptr;
    }
    const int stride = w+2;
    // Keep GIL: direct buffer callers cannot mutate inputs from another Python thread.
    for (int y=0; y<h; ++y) {
        const uint8_t *t=a+y*stride, *m=t+stride, *b=m+stride;
        int x=0;
#if AL_SIMD
        if (simd) for (;x+16<=w;x+=16) {
            auto load=[](const uint8_t* p){return _mm_loadu_si128(reinterpret_cast<const __m128i*>(p));};
            __m128i n=_mm_add_epi8(load(t+x),load(t+x+1));
            n=_mm_add_epi8(n,load(t+x+2)); n=_mm_add_epi8(n,load(m+x));
            n=_mm_add_epi8(n,load(m+x+2)); n=_mm_add_epi8(n,load(b+x));
            n=_mm_add_epi8(n,load(b+x+1)); n=_mm_add_epi8(n,load(b+x+2));
            __m128i born=_mm_setzero_si128(), alive=_mm_setzero_si128();
            for(int k=0;k<=8;++k){const auto eq=_mm_cmpeq_epi8(n,_mm_set1_epi8(static_cast<char>(k)));
                if(birth&(1<<k)) born=_mm_or_si128(born,eq);
                if(survive&(1<<k)) alive=_mm_or_si128(alive,eq);
            }
            const auto occupied=_mm_cmpeq_epi8(load(m+x+1),_mm_set1_epi8(1));
            const auto next=_mm_and_si128(_mm_or_si128(_mm_and_si128(occupied,alive),_mm_andnot_si128(occupied,born)),_mm_set1_epi8(1));
            _mm_storeu_si128(reinterpret_cast<__m128i*>(out+y*w+x),next);
        }
#endif
        for (;x<w;++x) {
            int n=t[x]+t[x+1]+t[x+2]+m[x]+m[x+2]+b[x]+b[x+1]+b[x+2];
            out[y*w+x]=static_cast<uint8_t>(((m[x+1]?survive:birth)>>n)&1);
        }
    }
    PyBuffer_Release(&src); PyBuffer_Release(&dst); Py_RETURN_NONE;
}
static PyObject* simd_available(PyObject*,PyObject*) {return PyBool_FromLong(AL_SIMD);}
static PyMethodDef methods[]={{"stencil",stencil,METH_VARARGS,"Exact binary stencil"},{"simd_available",simd_available,METH_NOARGS,"Compiled SSE2 support"},{nullptr,nullptr,0,nullptr}};
static PyModuleDef module={PyModuleDef_HEAD_INIT,"_native",nullptr,-1,methods};
PyMODINIT_FUNC PyInit__native(){return PyModule_Create(&module);}

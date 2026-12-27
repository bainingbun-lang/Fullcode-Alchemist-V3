/* Forced into a build only after it failed without: no includes, so the project's feature macros still decide. */
#pragma once
#if defined(__ANDROID__) && !defined(__cplusplus)
/* strverscmp from musl, Copyright (c) 2005-2020 Rich Felker, et al. (MIT): digit runs compare as numbers */
static inline int strverscmp(const char *left, const char *right)
{
    const unsigned char *l = (const unsigned char *)left, *r = (const unsigned char *)right;
    unsigned long i, start;
    int zeros = 1;

    for (start = i = 0; l[i] == r[i]; i++) {
        if (!l[i]) return 0;
        if (l[i] - '0' >= 10U) start = i + 1, zeros = 1;
        else if (l[i] != '0') zeros = 0;
    }
    if (l[start] - '1' < 9U && r[start] - '1' < 9U) {
        unsigned long j;
        for (j = i; l[j] - '0' < 10U; j++)
            if (r[j] - '0' >= 10U) return 1;
        if (r[j] - '0' < 10U) return -1;
    } else if (zeros && start < i && (l[i] - '0' < 10U || r[i] - '0' < 10U)) {
        return (unsigned char)(l[i] - '0') - (unsigned char)(r[i] - '0');
    }
    return l[i] - r[i];
}
#endif

#include "sum.hpp"
#include <numeric>

int sum(const std::vector<int>& values) { return std::accumulate(values.begin(), values.end(), 0); }

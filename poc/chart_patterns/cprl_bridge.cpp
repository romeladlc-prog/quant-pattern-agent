// Runs sroehling/ChartPatternRecognitionLib (MIT, d9bd25c0), unmodified and with
// its defaults, on a headerless "day,open,high,low,close" CSV; day = days since
// 1970-01-01. Prints "family,start,end,confirmed" with bar positions.
#include <cstdio>
#include <iostream>
#include "AscendingTriangleScanner.h"
#include "DescendingTriangleScanner.h"
#include "DoubleBottomScanner.h"
#include "FallingWedgeScanner.h"
#include "MultiPatternScanner.h"
#include "PatternMatchFilter.h"
#include "RectangleScanner.h"
#include "RisingWedgeScanner.h"
#include "SymetricTriangleScanner.h"

int main(int argc, char **argv) {
    using namespace boost::gregorian;
    std::FILE *f = argc > 1 ? std::fopen(argv[1], "r") : nullptr;
    if (!f) return 2;
    PeriodValCltnPtr vals(new PeriodValCltn());
    long day;
    double o, h, l, c;
    unsigned int n = 0;
    while (std::fscanf(f, "%ld,%lf,%lf,%lf,%lf", &day, &o, &h, &l, &c) == 5) {
        boost::posix_time::ptime t(date(1970, 1, 1)+days(day));
        vals->push_back(PeriodVal(t, o, h, l, c, 1000, n++));
    }
    std::fclose(f);
    PeriodValSegmentPtr chart(new PeriodValSegment(vals));
    auto print = [](const char *name, const PatternMatchListPtr &found) {
        PatternMatchListPtr kept = patternMatchFilter::filterUniqueLongestPatternSameEndDate(found);
        for (const PatternMatchPtr &m : *kept)
            std::cout << name << ',' << m->firstValue().perValIndex() << ',' << m->lastValue().perValIndex()
                      << ',' << m->isConfirmedMatch() << '\n';
    };
    print("tri_asc", AscendingTriangleScanner().scanPatternMatches(chart));
    print("tri_desc", DescendingTriangleScanner().scanPatternMatches(chart));
    print("tri_sym", SymetricTriangleScanner().scanPatternMatches(chart));
    print("wedge_rise", RisingWedgeScanner().scanPatternMatches(chart));
    print("wedge_fall", FallingWedgeScanner().scanPatternMatches(chart));
    print("rectangle", RectangleScanner().scanPatternMatches(chart));
    print("double_bottom", MultiPatternScanner(PatternScannerPtr(new DoubleBottomScanner())).scanPatternMatches(chart));
}

#include <stdio.h>

@interface Sum
+ (int)of:(int)a and:(int)b;
@end

@implementation Sum
+ (int)of:(int)a and:(int)b { return a + b; }
@end

int main(void) {
    printf("fca objc %d\n", [Sum of:40 and:2]);
    return 0;
}

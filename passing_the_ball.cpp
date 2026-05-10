#include <iostream>

using namespace std;

long long countReturnWays(int people, int passes) {
    long long atFirst = 1;
    long long atOthers = 0;

    for (int i = 0; i < passes; ++i) {
        long long nextAtFirst = atOthers;
        long long nextAtOthers = atFirst * (people - 1) + atOthers * (people - 2);
        atFirst = nextAtFirst;
        atOthers = nextAtOthers;
    }

    return atFirst;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    cout << countReturnWays(n, m) << '\n';

    return 0;
}

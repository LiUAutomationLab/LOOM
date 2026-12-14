"""A small random-forest regressor in numpy (no scikit-learn here): bagged regression trees with histogram splits and several outputs
at once. Features are binned once; each split scans the bins with cumulative sums, so a tree over thousands of rows builds quickly."""
import numpy as np


class Forest:
    def __init__(self, trees=60, max_depth=20, min_leaf=12, max_features=None, sample=8000, bins=40, seed=0):
        self.trees, self.max_depth, self.min_leaf, self.max_features, self.sample, self.bins = trees, max_depth, min_leaf, max_features, sample, bins
        self.rng = np.random.default_rng(seed)
        self.nodes = []

    def _bin(self, x):
        return np.stack([np.searchsorted(self.edges[j], x[:, j]) for j in range(x.shape[1])], axis=1).astype(np.int16)

    def fit(self, x, y, progress=None):
        x, y = np.asarray(x, float), np.asarray(y, float)
        self.edges = [np.unique(np.quantile(x[:, j], np.linspace(0, 1, self.bins + 1)[1:-1])) for j in range(x.shape[1])]
        self.y_mean, self.y_std = y.mean(axis=0), y.std(axis=0) + 1e-12
        xb, ys = self._bin(x), (y - self.y_mean) / self.y_std
        self.max_features_ = self.max_features or max(1, int(round(np.sqrt(x.shape[1]))) + 1)
        self.nodes = []
        for k in range(self.trees):
            rows = self.rng.integers(0, len(x), min(self.sample, len(x)))
            self.nodes.append(self._grow(xb[rows], ys[rows]))
            if progress:
                progress(k + 1, self.trees)
        return self

    def _grow(self, xb, y):
        feature, cut, left, right, value = [], [], [], [], []

        def new(idx):
            feature.append(-1); cut.append(0); left.append(-1); right.append(-1); value.append(y[idx].mean(axis=0))
            return len(feature) - 1

        everything = np.arange(len(xb))
        stack = [(new(everything), everything, 0)]
        n_bins = self.bins + 1
        while stack:
            node, idx, depth = stack.pop()
            if depth >= self.max_depth or len(idx) < 2 * self.min_leaf:
                continue
            best_gain, best = 0.0, None
            sub_y = y[idx]
            total = sub_y.sum(axis=0)
            base = (total ** 2).sum() / len(idx)
            for j in self.rng.choice(xb.shape[1], self.max_features_, replace=False):
                col = xb[idx, j]
                count = np.bincount(col, minlength=n_bins)
                sums = np.stack([np.bincount(col, weights=sub_y[:, o], minlength=n_bins) for o in range(y.shape[1])], axis=1)
                n_left, s_left = np.cumsum(count)[:-1], np.cumsum(sums, axis=0)[:-1]
                n_right, s_right = len(idx) - n_left, total - s_left
                ok = (n_left >= self.min_leaf) & (n_right >= self.min_leaf)
                if not ok.any():
                    continue
                gain = np.where(ok, (s_left ** 2).sum(axis=1) / np.maximum(n_left, 1) + (s_right ** 2).sum(axis=1) / np.maximum(n_right, 1) - base, -1)
                b = int(gain.argmax())
                if gain[b] > best_gain:
                    best_gain, best = float(gain[b]), (int(j), b)
            if best is None:
                continue
            j, b = best
            go_left = xb[idx, j] <= b
            feature[node], cut[node] = j, b
            left[node], right[node] = new(idx[go_left]), new(idx[~go_left])
            stack.append((left[node], idx[go_left], depth + 1))
            stack.append((right[node], idx[~go_left], depth + 1))
        return tuple(np.array(a) for a in (feature, cut, left, right, value))

    def predict(self, x):
        xb = self._bin(np.asarray(x, float))
        rows = np.arange(len(xb))
        total = 0.0
        for feature, cut, left, right, value in self.nodes:
            at = np.zeros(len(xb), dtype=np.int64)
            while True:
                f = feature[at]
                live = f >= 0
                if not live.any():
                    break
                go = xb[rows, np.where(live, f, 0)] <= cut[at]
                at = np.where(live, np.where(go, left[at], right[at]), at)
            total = total + value[at]
        return total / len(self.nodes) * self.y_std + self.y_mean

    def importance(self, x, y, names, seed=0):
        """How much the error grows when one input is shuffled: the paper's feature-importance question, answered for any model."""
        rng = np.random.default_rng(seed)
        base = np.mean((self.predict(x) - y) ** 2 / self.y_std ** 2)
        out = {}
        for j, name in enumerate(names):
            shuffled = x.copy()
            shuffled[:, j] = rng.permutation(shuffled[:, j])
            out[name] = float(max(np.mean((self.predict(shuffled) - y) ** 2 / self.y_std ** 2) - base, 0.0))
        total = sum(out.values()) or 1.0
        return {k: v / total for k, v in out.items()}

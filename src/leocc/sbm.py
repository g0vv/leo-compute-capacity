"""NASA Standard Breakup Model fragment tables, integrated instead of sampled.

MOCAT-pySSEM draws every fragment of a collision at random (20 samples per fragment, once per
altitude shell). For a collision of two 2-tonne satellites counted down to 1 cm that is tens of
millions of draws per pair of species, and the result changes from run to run.

This module evaluates the same formulas as expected values:

    number of fragments larger than d [m]     N(>d) = 0.1 * M^0.75 * d^-1.71
    mean area of a fragment [m2]              A = 0.556945 * d^2.0047077
    area-to-mass ratio                        log10(A/m) normal, parameters depend on d
    separation speed [m/s]                    log10(dv) = 0.9 * log10(A/m) + 2.9 + N(0, 0.4)

M is the mass that fragments: both masses [kg] in a catastrophic collision, otherwise the
mass of the smaller object times the square of the impact speed in km/s.
(Johnson et al. 2001, Adv. Space Res. 28, 1377; the coefficients are those in pySSEM's code.)

`am_model`:
  "nasa"     the NASA model as published: below 8 cm one normal mode of its own (a 1 cm fragment
             weighs about 0.1 g), above 11 cm two modes as two populations, a bridge between
  "mixture"  the two large-fragment modes at every size, as two populations
  "blend"    pySSEM/MOCAT convention: one normal variable, the weighted sum of the two modes,
             at every size
"""
from __future__ import annotations

import numpy as np
from scipy.special import ndtr

SIZE_EXP = -1.71
X_GRID = np.linspace(-6.0, 3.0, 721)      # log10 of area-to-mass [m2/kg]
Z_NODES = np.linspace(-4.0, 4.0, 65)      # standard normal nodes for the speed scatter
Z_W = np.exp(-0.5 * Z_NODES ** 2)
Z_W /= Z_W.sum()


def am_params(logd):
    """Area-to-mass parameters of spacecraft fragments (pySSEM `calculate_amsms_not_rocket_body`)."""
    logd = np.asarray(logd, dtype=float)
    alpha = np.where(logd <= -1.95, 0.0, np.where(logd < 0.55, 0.3 + 0.4 * (logd + 1.2), 1.0))
    mu1 = np.where(logd <= -1.1, -0.6, np.where(logd < 0.0, -0.6 - 0.318 * (logd + 1.1), -0.95))
    s1 = np.where(logd <= -1.3, 0.1, np.where(logd < -0.3, 0.1 + 0.2 * (logd + 1.3), 0.3))
    mu2 = np.where(logd <= -0.7, -1.2, np.where(logd < -0.1, -1.2 - 1.333 * (logd + 0.7), -2.0))
    s2 = np.where(logd <= -0.5, 0.5, np.where(logd < -0.3, 0.5 - (logd + 0.5), 0.3))
    return alpha, mu1, s1, mu2, s2


def am_params_small(logd):
    """Area-to-mass parameters of fragments smaller than 8 cm (Johnson et al. 2001, eq. for Lc < 8 cm)."""
    logd = np.asarray(logd, dtype=float)
    mu = np.where(logd <= -1.75, -0.3, np.where(logd < -1.25, -0.3 - 1.4 * (logd + 1.75), -1.0))
    s = np.where(logd <= -3.5, 0.2, 0.2 + 0.1333 * (logd + 3.5))
    return mu, s


def am_median_small(d):
    """Median area-to-mass ratio [m2/kg] of a small fragment of size d [m]."""
    return 10.0 ** am_params_small(np.log10(d))[0]


def area_of(d):
    """Mean cross-section [m2] of a fragment of characteristic length d [m]."""
    d = np.asarray(d, dtype=float)
    return np.where(d < 0.00167, 0.540424 * d ** 2, 0.556945 * d ** 2.0047077)


def _x_weights(logd, am_model):
    """Probability of each X_GRID cell for fragments of size d; array [n_d, n_x]."""
    logd = np.asarray(logd, dtype=float)
    alpha, mu1, s1, mu2, s2 = (np.asarray(v)[:, None] for v in am_params(logd))
    step = X_GRID[1] - X_GRID[0]
    lo, hi = X_GRID[None, :] - step / 2, X_GRID[None, :] + step / 2

    def cell(mu, s):
        return ndtr((hi - mu) / s) - ndtr((lo - mu) / s)

    if am_model == "blend":
        mu = alpha * mu1 + (1 - alpha) * mu2
        s = np.sqrt((alpha * s1) ** 2 + ((1 - alpha) * s2) ** 2)
        return cell(mu, s)
    large = alpha * cell(mu1, s1) + (1 - alpha) * cell(mu2, s2)
    if am_model == "mixture":
        return large
    if am_model == "nasa":
        mu, sd = (np.asarray(v)[:, None] for v in am_params_small(logd))
        small = cell(mu, sd)
        # share of the large-fragment law: 0 below 8 cm, 1 above 11 cm, linear in log size between
        w = np.clip((logd - np.log10(0.08)) / (np.log10(0.11) - np.log10(0.08)), 0.0, 1.0)[:, None]
        return (1.0 - w) * small + w * large
    raise ValueError(am_model)


def _speed_bins(dv_edges_ms):
    """Share of fragments whose velocity component along one axis falls in each bin, per X_GRID
    cell; array [n_x, n_bins]. A random direction gives a component uniform in [-dv, +dv]."""
    logdv = 0.9 * X_GRID[:, None] + 2.9 + 0.4 * Z_NODES[None, :]
    dv = 10.0 ** logdv                                         # [n_x, n_z], m/s
    lo = np.clip(dv_edges_ms[None, None, :-1], -dv[:, :, None], dv[:, :, None])
    hi = np.clip(dv_edges_ms[None, None, 1:], -dv[:, :, None], dv[:, :, None])
    share = (hi - lo) / (2.0 * dv[:, :, None])                 # [n_x, n_z, n_bins]
    return np.einsum("xzb,z->xb", share, Z_W)


class FragmentTables:
    """Fragment counts per mass class and per shell offset, for any collision.

    mass_edges   edges [kg] of the classes that receive fragments (ascending); fragments lighter
                 than the first edge or heavier than the last are not followed
    lc           smallest fragment counted [m]
    dv_bin_ms    speed that moves a fragment by one shell [m/s]
    n_offsets    fragments can move up to this many shells up or down
    shift        0 = bins centred on the shell; 0.5 = pySSEM's bins (half a shell upward)
    """

    def __init__(self, mass_edges, lc=0.01, dv_bin_ms=None, n_offsets=0, shift=0.0,
                 am_model="mixture", n_d=600, yield_factor=1.0):
        self.mass_edges = np.asarray(mass_edges, dtype=float)
        self.lc = float(lc)
        self.n_classes = len(self.mass_edges) - 1
        self.n_offsets = int(n_offsets)
        d_edges = np.logspace(np.log10(lc), 0.0, n_d + 1)
        self.d_edges = d_edges
        d_mid = np.sqrt(d_edges[:-1] * d_edges[1:])
        # times M^0.75; yield_factor scales every count (3.5 = the excess found in the DebriSat test)
        self.count_per_m = yield_factor * 0.1 * (d_edges[:-1] ** SIZE_EXP - d_edges[1:] ** SIZE_EXP)
        area = 0.556945 * d_mid ** 2.0047077
        w = _x_weights(np.log10(d_mid), am_model)                     # [n_d, n_x]
        mass = area[:, None] / 10.0 ** X_GRID[None, :]                # [n_d, n_x]
        cls = np.searchsorted(self.mass_edges, mass, side="right") - 1
        cls = np.where(mass >= self.mass_edges[-1], -1, cls)          # beyond the last edge: not counted
        # (lighter than the first edge gives -1 as well: fragments below the lethal mass are not followed)
        if self.n_offsets:
            o = np.arange(-self.n_offsets, self.n_offsets + 2) - 0.5 - shift
            pv = _speed_bins(o * dv_bin_ms)                           # [n_x, 2*n_offsets+1]
        else:
            pv = np.ones((len(X_GRID), 1))
        n_o = pv.shape[1]
        # per size bin: expected fragments per unit M^0.75, by class and offset; plus mass and area sums
        self.per_d = np.zeros((n_d, self.n_classes, n_o))
        self.mass_per_d = np.zeros((n_d, self.n_classes))
        self.area_per_d = np.zeros((n_d, self.n_classes))
        self.count_all_per_d = np.zeros((n_d, self.n_classes))
        for c in range(self.n_classes):
            wc = np.where(cls == c, w, 0.0)                           # [n_d, n_x]
            self.per_d[:, c, :] = self.count_per_m[:, None] * (wc @ pv)
            self.count_all_per_d[:, c] = self.count_per_m * wc.sum(axis=1)
            self.mass_per_d[:, c] = self.count_per_m * (wc * mass).sum(axis=1)
            self.area_per_d[:, c] = self.count_per_m * wc.sum(axis=1) * area
        self._cum = np.concatenate([np.zeros((1, self.n_classes, n_o)), np.cumsum(self.per_d, axis=0)])
        self._cum_all = np.concatenate([np.zeros((1, self.n_classes)), np.cumsum(self.count_all_per_d, axis=0)])

    def _upto(self, cum, d_max):
        """Sum of the per-size rows from lc up to d_max (linear inside the last bin, in log d)."""
        if d_max <= self.lc:
            return np.zeros(cum.shape[1:])
        x = np.log(min(d_max, 1.0) / self.lc) / np.log(1.0 / self.lc) * (len(self.d_edges) - 1)
        k = min(int(np.floor(x)), len(self.d_edges) - 2)
        f = x - k
        return cum[k] + f * (cum[k + 1] - cum[k])

    def table(self, m_param, d_max):
        """Expected fragments [class, offset] for SBM mass parameter `m_param` and largest size `d_max` [m]."""
        return m_param ** 0.75 * self._upto(self._cum, d_max)

    def counts(self, m_param, d_max):
        """Expected fragments per class wherever they go (no loss beyond the farthest offset)."""
        return m_param ** 0.75 * self._upto(self._cum_all, d_max)

    def class_means(self, d_lo=None, d_hi=1.0):
        """Mean mass [kg] and mean area [m2] of the fragments in each class, for sizes d_lo..d_hi."""
        sel = (self.d_edges[:-1] >= (d_lo or self.lc) * 0.999) & (self.d_edges[1:] <= d_hi * 1.001)
        n = self.count_all_per_d[sel].sum(axis=0)
        with np.errstate(invalid="ignore", divide="ignore"):
            return self.mass_per_d[sel].sum(axis=0) / n, self.area_per_d[sel].sum(axis=0) / n, n


def collision_mass(m1, m2, v_kms):
    """SBM mass parameter and whether the collision is catastrophic (40 J/g on the heavier object)."""
    small, large = min(m1, m2), max(m1, m2)
    joule_per_gram = small * (v_kms * 1000.0) ** 2 / (2.0 * large * 1000.0)
    if joule_per_gram >= 40.0:
        return m1 + m2, True
    return small * v_kms ** 2, False

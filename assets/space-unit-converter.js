/* Global Social Hub — Space Unit & Scale Converter (sample, 2026-12-24)
   Shared conversion logic: used by the page and by test-converter.js (Node).
   Constants (exact / defined values):
     1 light-year = 9.4607304725808e12 km  (c x Julian year of 365.25 days)
     1 AU         = 149,597,870.7 km       (IAU defined value)
     1 mile       = 1.609344 km            (exact, international mile)
     1 parsec     = 648,000/pi AU          (IAU definition) = 3.0856775814913673e13 km
*/
(function (root, factory) {
  if (typeof module === 'object' && module.exports) { module.exports = factory(); }
  else { root.GSHConverter = factory(); }
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var LY_KM = 9.4607304725808e12;
  var AU_KM = 149597870.7;
  var MILE_KM = 1.609344;
  var PC_KM = (648000 / Math.PI) * AU_KM;

  var DISTANCE_KM = { ly: LY_KM, pc: PC_KM, au: AU_KM, km: 1, mi: MILE_KM };
  var DISTANCE_LABEL = {
    ly: 'light-years', pc: 'parsecs', au: 'AU (astronomical units)',
    km: 'kilometers', mi: 'miles'
  };
  var DISTANCE_SHORT = { ly: 'ly', pc: 'pc', au: 'AU', km: 'km', mi: 'mi' };

  function convertDistance(value, from, to) {
    if (!isFinite(value)) return NaN;
    return (value * DISTANCE_KM[from]) / DISTANCE_KM[to];
  }
  function distanceInKm(value, from) { return value * DISTANCE_KM[from]; }

  /* Temperature: convert through Kelvin. */
  function toKelvin(value, from) {
    if (from === 'k') return value;
    if (from === 'c') return value + 273.15;
    return (value - 32) * 5 / 9 + 273.15; /* f */
  }
  function fromKelvin(k, to) {
    if (to === 'k') return k;
    if (to === 'c') return k - 273.15;
    return (k - 273.15) * 9 / 5 + 32; /* f */
  }
  function convertTemperature(value, from, to) {
    if (!isFinite(value)) return NaN;
    return fromKelvin(toKelvin(value, from), to);
  }
  var TEMP_LABEL = { k: 'Kelvin (K)', c: 'Celsius (°C)', f: 'Fahrenheit (°F)' };
  var TEMP_SHORT = { k: 'K', c: '°C', f: '°F' };

  /* Sensible significant figures for display: grouped commas, up to
     12 significant figures, scientific notation only for the very
     large (>= 1e16) or very small (< 1e-4, non-zero). */
  function formatNumber(n) {
    if (!isFinite(n)) return '—';
    if (n === 0) return '0';
    var abs = Math.abs(n);
    if (abs >= 1e16 || abs < 1e-4) {
      var s = n.toExponential(6); /* 7 sig figs */
      s = s.replace(/(\.\d*?)0+e/, '$1e').replace(/\.e/, 'e');
      return s.replace('e+', ' × 10^').replace('e', ' × 10^');
    }
    var rounded = Number(n.toPrecision(abs >= 1e12 ? 14 : 12));
    return rounded.toLocaleString('en-US', { maximumFractionDigits: 10 });
  }
  /* Plain (no commas) value for putting back into an input field. */
  function plainNumber(n) {
    if (!isFinite(n)) return '';
    if (n === 0) return '0';
    var abs = Math.abs(n);
    if (abs >= 1e16 || abs < 1e-4) return String(Number(n.toPrecision(10)));
    return String(Number(n.toPrecision(abs >= 1e12 ? 14 : 12)));
  }
  /* Short ratio for scale lines: 3 significant figures. */
  function formatRatio(n) {
    if (!isFinite(n) || n === 0) return '0';
    var abs = Math.abs(n);
    if (abs >= 1e12 || abs < 0.001) return formatNumber(n);
    return Number(n.toPrecision(3)).toLocaleString('en-US', { maximumFractionDigits: 3 });
  }

  /* Compact card value: '40.17 trillion', '268,522', '1.30183'.
     The exact grouped figure is shown separately under it. */
  function formatCard(n) {
    if (!isFinite(n)) return '—';
    if (n === 0) return '0';
    var abs = Math.abs(n);
    var scales = [[1e15, 'quadrillion'], [1e12, 'trillion'], [1e9, 'billion'], [1e6, 'million']];
    for (var i = 0; i < scales.length; i++) {
      if (abs >= scales[i][0]) {
        return Number((n / scales[i][0]).toPrecision(5)).toLocaleString('en-US', { maximumFractionDigits: 4 }) + ' ' + scales[i][1];
      }
    }
    if (abs < 1e-4) return formatNumber(n);
    return Number(n.toPrecision(7)).toLocaleString('en-US', { maximumFractionDigits: 6 });
  }

  var MOON_KM = 384400;                 /* mean Earth–Moon distance */
  var PROXIMA_LY = 4.246;               /* nearest star */
  var MILKY_WAY_LY = 100000;            /* approx. disk diameter */
  var ANDROMEDA_LY = 2537000;           /* approx. distance */

  /* 'about 3 times X' / 'about the same as X' / 'about 0.25 of X' */
  function timesPhrase(ratio, noun) {
    if (ratio > 0.995 && ratio < 1.005) return 'about the same as ' + noun;
    if (ratio < 1) return 'about ' + formatRatio(ratio) + ' of ' + noun;
    return 'about ' + formatRatio(ratio) + ' times ' + noun;
  }

  function distanceScaleLine(km) {
    if (!isFinite(km) || km < 0) return 'Enter a distance to see how it compares with familiar landmarks.';
    if (km === 0) return 'Zero distance — you are already there.';
    var ly = km / LY_KM, au = km / AU_KM;
    if (km < MOON_KM * 0.995) {
      return 'That is about ' + formatRatio(km / MOON_KM) + ' of the way from Earth to the Moon (384,400 km).';
    }
    if (au < 2) {
      return 'That is ' + timesPhrase(km / MOON_KM, 'the Earth–Moon distance') + ' — ' +
        timesPhrase(au, 'the Earth–Sun distance') + '.';
    }
    if (ly < 1) {
      return 'That is ' + timesPhrase(au, 'the Earth–Sun distance') + '. Light itself would need about ' +
        formatRatio(ly * 365.25) + ' days to cross it.';
    }
    if (ly < PROXIMA_LY * 2) {
      return 'That is ' + timesPhrase(ly / PROXIMA_LY, 'the distance to Proxima Centauri, our nearest star (4.246 light-years)') +
        ', and light needs ' + formatRatio(ly) + ' years to cross it.';
    }
    if (ly < MILKY_WAY_LY) {
      return 'Light needs ' + formatRatio(ly) + ' years to cross that. It is ' +
        timesPhrase(ly / MILKY_WAY_LY, 'the width of the Milky Way (roughly 100,000 light-years across)') + '.';
    }
    if (ly < ANDROMEDA_LY) {
      return 'That is ' + timesPhrase(ly / MILKY_WAY_LY, 'the width of the Milky Way') + ', and ' +
        timesPhrase(ly / ANDROMEDA_LY, 'the way to the Andromeda Galaxy') + '.';
    }
    return 'That is ' + timesPhrase(ly / ANDROMEDA_LY, 'the distance to the Andromeda Galaxy (about 2.54 million light-years)') + '. Light set out ' +
      formatRatio(ly) + ' years ago to get here.';
  }

  function temperatureScaleLine(kelvin) {
    if (!isFinite(kelvin)) return 'Enter a temperature to see how it compares with familiar landmarks.';
    if (kelvin < 0) return 'That is below absolute zero (0 K) — colder than anything can physically be. Check the number and try again.';
    if (kelvin === 0) return 'That is absolute zero — the coldest temperature physics allows, where atoms nearly stop moving.';
    if (kelvin < 273.15) {
      return 'That is ' + formatRatio(273.15 - kelvin) + ' Celsius degrees below the freezing point of water (0 °C / 32 °F).';
    }
    if (kelvin < 310.15) {
      return 'That sits between the freezing point of water (0 °C) and normal human body temperature (about 37 °C / 98.6 °F).';
    }
    if (kelvin < 373.15) {
      return 'That is hotter than human body temperature (about 37 °C) but still below the boiling point of water (100 °C / 212 °F).';
    }
    if (kelvin < 5778) {
      return 'That is ' + timesPhrase(kelvin / 373.15, 'the boiling point of water measured in Kelvin') + ' — far beyond anything in a kitchen, yet still cooler than the surface of the Sun (5,778 K).';
    }
    if (kelvin < 15000000) {
      return 'That is ' + timesPhrase(kelvin / 5778, 'the surface temperature of the Sun (5,778 K)') + ', measured the Kelvin way.';
    }
    return 'That is in the territory of the Sun’s core, which reaches about 15 million Kelvin — hot enough for hydrogen fusion.';
  }

  return {
    LY_KM: LY_KM, AU_KM: AU_KM, MILE_KM: MILE_KM, PC_KM: PC_KM,
    DISTANCE_KM: DISTANCE_KM, DISTANCE_LABEL: DISTANCE_LABEL, DISTANCE_SHORT: DISTANCE_SHORT,
    TEMP_LABEL: TEMP_LABEL, TEMP_SHORT: TEMP_SHORT,
    convertDistance: convertDistance, distanceInKm: distanceInKm,
    convertTemperature: convertTemperature, toKelvin: toKelvin, fromKelvin: fromKelvin,
    formatNumber: formatNumber, plainNumber: plainNumber, formatCard: formatCard, formatRatio: formatRatio,
    distanceScaleLine: distanceScaleLine, temperatureScaleLine: temperatureScaleLine
  };
}));

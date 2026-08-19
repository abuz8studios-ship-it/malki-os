/** Match abuz8ai.com — warm cream + Pixar accents + soft palette. Vision-safe. */
module.exports = {
  content: ['./frontend/index.html', './frontend/src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#FAFAF7',
        surface: '#FFFFFF',
        primary: '#2E75B6',
        accent: '#5B9BD5',
        coral: '#FF8A5B',
        gold: '#F5C04A',
        leaf: '#58C29A',
        plum: '#A687D8',
        ink: '#1A2233',
        muted: '#6B7280',
        border: '#E8E6DF',
        rule: '#DDD9CE',
        success: '#22C55E',
        warning: '#F59E0B',
        danger: '#EF4444',
      },
      fontFamily: {
        sans: ['Inter','system-ui','sans-serif'],
        serif: ['Fraunces','Georgia','serif'],
        mono: ['JetBrains Mono','ui-monospace','monospace'],
      },
      boxShadow: {
        soft: '0 4px 16px rgba(46,117,182,.06)',
        card: '0 12px 40px rgba(46,117,182,.10)',
      },
    },
  },
  plugins: [],
};

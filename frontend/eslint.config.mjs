import nextVitals from 'eslint-config-next/core-web-vitals';

const config = [
    ...nextVitals,
    {
        ignores: ['.next/**', 'node_modules/**', 'playwright-report/**', 'test-results/**', 'src/vendor/**'],
    },
];

export default config;
import type { Config } from 'tailwindcss';
const config: Config = { content: ['./app/**/*.{js,ts,jsx,tsx,mdx}', './components/**/*.{js,ts,jsx,tsx,mdx}'], theme: { extend: { colors: { ink: '#18332d', leaf: '#53755b', sand: '#f5f3ed', saffron: '#d58b3f' }, fontFamily: { serif: ['Georgia', 'serif'] } } }, plugins: [] };
export default config;

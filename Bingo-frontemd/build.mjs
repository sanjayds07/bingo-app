import { build } from 'vite';

// Some Windows environments deny native helper processes. Keep regular Vite
// optimizations everywhere else and use TypeScript in-process on that error.
try {
  await build();
} catch (error) {
  if (process.platform !== 'win32' || error.code !== 'EPERM' || error.syscall !== 'spawn') {
    throw error;
  }
  console.warn('Native compiler unavailable. Using in-process TypeScript build.');
  const { default: config } = await import('./vite.config.ts');
  const { default: ts } = await import('typescript');
  const options = config();
  await build({
    ...options,
    configFile: false,
    resolve: { ...options.resolve, preserveSymlinks: true },
    esbuild: false,
    build: {
      target: 'esnext', minify: false, cssMinify: false,
      rollupOptions: {
        onwarn(warning, warn) {
          if (warning.code !== 'MODULE_LEVEL_DIRECTIVE') warn(warning);
        },
      },
    },
    plugins: [
      ...options.plugins.filter(plugin => !Array.isArray(plugin) || !plugin.some(p => p.name.startsWith('vite:react'))),
      {
        name: 'in-process-typescript',
        enforce: 'pre',
        transform(source, id) {
          if (!/\.[cm]?[jt]sx?$/.test(id)) return;
          const code = source.replace(/\bprocess\.env\??\.NODE_ENV\b/g, '"production"');
          if (!/\.tsx?$/.test(id)) return code === source ? null : code;
          return ts.transpileModule(code, {
            fileName: id,
            compilerOptions: {
              jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022,
            },
          }).outputText;
        },
      },
    ],
  });
}

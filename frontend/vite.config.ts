import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig(({ mode }) => ({
  // GitHub Pages 子路径部署时用 --mode pages 构建（base=/Autoinsight-ai/）；本地/Netlify 保持根路径
  base: mode === 'pages' ? '/Autoinsight-ai/' : '/',
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icon-192.png', 'icon-512.png'],
      manifest: {
        name: 'AutoInsight AI 汽车产业情报雷达',
        short_name: 'AutoInsight',
        description: '汽车产业智能情报与制造投资机会雷达',
        lang: 'zh-CN',
        start_url: './',
        display: 'standalone',
        background_color: '#0f2540',
        theme_color: '#0f2540',
        icons: [
          { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any maskable' }
        ],
        share_target: {
          action: './share-target',
          method: 'GET',
          params: { title: 'title', text: 'text', url: 'url' }
        }
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,png,svg,woff2}'],
        // 静态数据快照不进预缓存：每日更新后手机必须拿到新JSON（配合Netlify no-cache头）
        globIgnores: ['**/data/**'],
        navigateFallback: mode === 'pages' ? '/Autoinsight-ai/index.html' : '/index.html',
        navigateFallbackDenylist: [/^\/api/, /^\/share-target/],
        runtimeCaching: [
          {
            // API数据：网络优先，离线回退缓存（历史新闻离线阅读）
            urlPattern: /\/api\/(articles|briefings|customers|opportunities|stats|categories|sources|health|research)/,
            handler: 'NetworkFirst',
            options: {
              cacheName: 'autoinsight-api',
              networkTimeoutSeconds: 6,
              expiration: { maxEntries: 300, maxAgeSeconds: 7 * 24 * 3600 },
              cacheableResponse: { statuses: [200] }
            }
          }
        ]
      }
    })
  ],
  server: {
    host: '0.0.0.0',
    port: 5300,
    proxy: { '/api': { target: 'http://127.0.0.1:8301', changeOrigin: true } }
  }
}))
// AutoInsight 运行时配置（本地/局域网部署全部留默认值，同源访问后端）。
//
// 【Netlify静态展示版】把下面改为 true：读取每日由GitHub Actions采集导出的 /data/*.json
window.AUTOINSIGHT_STATIC = false;
//
// 【可选】静态页+公网完整版后端：填写后端HTTPS地址（与STATIC模式二选一）
// window.AUTOINSIGHT_API_BASE = 'https://autoinsight-xxxx.trycloudflare.com';
window.AUTOINSIGHT_API_BASE = '';
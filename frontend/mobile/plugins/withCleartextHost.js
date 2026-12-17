/**
 * Expo Config Plugin：为 Android 注入定向明文网络配置（仅放行上海 ECS IP 与本机回环地址）。
 * 既满足无备案域名裸 IP 端口访问需求，又避免全局开启不安全的 usesCleartextTraffic。
 */
const fs = require('fs');
const path = require('path');
const { withAndroidManifest, withDangerousMod } = require('expo/config-plugins');

const ALLOWED_CLEARTEXT_HOSTS = ['8.153.177.51', '127.0.0.1', 'localhost', '10.0.2.2'];

const NETWORK_SECURITY_XML = `<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
  <base-config cleartextTrafficPermitted="false" />
  <domain-config cleartextTrafficPermitted="true">
${ALLOWED_CLEARTEXT_HOSTS.map((host) => `    <domain includeSubdomains="false">${host}</domain>`).join('\n')}
  </domain-config>
</network-security-config>
`;

/** 写入 res/xml/network_security_config.xml 并在 AndroidManifest 中引用。 */
function withCleartextHost(config) {
  config = withDangerousMod(config, [
    'android',
    async (modConfig) => {
      const xmlDir = path.join(
        modConfig.modRequest.platformProjectRoot,
        'app',
        'src',
        'main',
        'res',
        'xml'
      );
      fs.mkdirSync(xmlDir, { recursive: true });
      fs.writeFileSync(path.join(xmlDir, 'network_security_config.xml'), NETWORK_SECURITY_XML, 'utf8');
      return modConfig;
    },
  ]);

  config = withAndroidManifest(config, (modConfig) => {
    const app = modConfig.modResults.manifest.application?.[0];
    if (app) {
      app.$['android:networkSecurityConfig'] = '@xml/network_security_config';
    }
    return modConfig;
  });

  return config;
}

module.exports = withCleartextHost;

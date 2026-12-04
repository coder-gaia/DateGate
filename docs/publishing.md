# Build e publicação estática

O artefato `dategate-static` do GitHub Actions contém o site, o manifesto, os relatórios e os downloads sintéticos. O pipeline executa os testes, gera e verifica os relatórios, constrói o frontend e testa o build em Chromium antes de guardar o artefato.

## Reproduzir o build

Na raiz de um checkout limpo, execute os comandos abaixo com `uv` e Node.js 24 LTS instalados.

```sh
uv sync --locked --no-dev
npm --prefix web ci
uv run --locked --no-dev dategate demo --output web/public/reports
npm --prefix web run build
```

O build contém `web/dist/index.html` e `web/dist/reports/manifest.json`. Rode `npm --prefix web run preview` na raiz e abra o endereço mostrado pelo Vite. A demonstração lê os arquivos estáticos gerados neste passo. Use o [roteiro local](../README.md) para exercitar o motor com outros lotes.

## Publicar quando solicitado

1. Baixe o artefato `dategate-static` da execução bem-sucedida do GitHub Actions e extraia o ZIP. A pasta a publicar deve conter `index.html`, `assets/` e `reports/`.
2. Em um projeto Cloudflare Pages configurado para Direct Upload, envie a pasta extraída pelo painel do provedor. Os arquivos estáticos são elegíveis no plano Free dentro dos limites do projeto. Confirme as cotas vigentes antes de enviar. [Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/) · [Limites do Pages](https://developers.cloudflare.com/pages/platform/limits/) · [Preços de arquivos estáticos](https://developers.cloudflare.com/pages/functions/pricing/)
3. Para usar um subdomínio como `dategate.alexandregaia.me`, associe-o primeiro no painel do projeto Pages. Se o DNS estiver em outro provedor, crie apenas o `CNAME` desse subdomínio apontando para o endereço `pages.dev` informado pelo Cloudflare. Aguarde a validação e confirme o HTTPS. [Domínios personalizados no Pages](https://developers.cloudflare.com/pages/configuration/custom-domains/)
4. Abra a URL publicada, selecione um lote, recarregue a rota `#problemas` e baixe um relatório. Confirme que os números e o download pertencem ao lote escolhido.

GitHub Pages também pode servir o artefato do repositório público. Para publicar a partir de uma branch, coloque os arquivos extraídos na raiz de uma branch de publicação, inclua um arquivo vazio `.nojekyll` e configure **Settings → Pages → Deploy from a branch** para essa branch. Para um subdomínio, configure-o nas opções do Pages e use um `CNAME` para o domínio padrão da conta, sem o nome do repositório no registro DNS. [Fonte de publicação do GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [Domínios no GitHub Pages](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)

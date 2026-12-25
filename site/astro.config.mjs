import starlight from "@astrojs/starlight";
import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://abdullahrather.github.io",
  base: "/chargeweave",
  trailingSlash: "always",
  integrations: [
    starlight({
      title: "Chargeweave",
      logo: { light: "../brand/logo.svg", dark: "../brand/logo-on-dark.svg" },
      favicon: "/favicon.svg",
      social: [{ icon: "github", label: "GitHub", href: "https://github.com/abdullahrather/chargeweave" }],
      customCss: ["@fontsource-variable/geist", "./src/styles/theme.css"],
      components: { Hero: "./src/components/Hero.astro" },
      credits: false,
      head: [
        { tag: "meta", attrs: { property: "og:image", content: "https://abdullahrather.github.io/chargeweave/preview.png" } },
        { tag: "meta", attrs: { name: "twitter:card", content: "summary_large_image" } },
      ],
      sidebar: [
        { label: "Start", items: ["features", "run-locally", "simulator", "server", "kubernetes"] },
        { label: "How it works", items: ["planning", "battery", "building-meter", "costs", "assistant", "personal-data", "security"] },
        { label: "Results", items: [{ label: "What was measured", link: "/results/" }, "results/load-test", "results/optimiser", "results/interoperability"] },
        { label: "Programs and apps", items: ["sdk", "driver-app", "technician-app"] },
      ],
    }),
  ],
});

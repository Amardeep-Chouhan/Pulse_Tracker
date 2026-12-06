import { useState } from "react";
const guides = {
  "Vite / React": {
    file: "frontend/public/pulsetrack-verify.txt",
    script: "frontend/index.html, just above </head>",
  },
  "Next.js": {
    file: "public/pulsetrack-verify.txt",
    script:
      "the shared app/layout.tsx or pages/_app.tsx using next/script with src and data-website-id from your snippet",
  },
  "Static HTML": {
    file: "pulsetrack-verify.txt beside the published index.html",
    script: "the shared head template or the head of each page",
  },
};
export default function Guide() {
  const [platform, setPlatform] = useState<keyof typeof guides>("Vite / React");
  const g = guides[platform];
  return (
    <section className="card guide">
      <small className="accent">Developer guide</small>
      <h2>Connect your website</h2>
      <label>
        Project type
        <select
          value={platform}
          onChange={(e) => setPlatform(e.target.value as keyof typeof guides)}
        >
          {Object.keys(guides).map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </label>
      <ol>
        <li>
          <h3>Register the final domain</h3>
          <p>
            Open your deployed website, copy the address after any redirects,
            and use Add website above. Select that domain before generating its
            challenge.
          </p>
        </li>
        <li>
          <h3>Prove ownership</h3>
          <p>
            Choose Verification file and get instructions. Create a plain text
            file at <code>{g.file}</code>. Paste only the exact value shown for
            this site, save, and deploy.
          </p>
          <img
            src="/guide-file.svg"
            alt="Example project tree showing a verification file inside the public folder"
          />
          <p>
            Open the verification URL in a private window. You should see the
            exact text. A storefront or 404 means the file was published at the
            wrong path. Once the text matches, click Verify ownership.
          </p>
          <details>
            <summary>Use DNS verification instead</summary>
            <p>
              At your domain’s DNS provider, add a TXT record using the record
              name and value shown in PulseTrack. If the provider appends your
              domain, enter only the relative name. Save, wait for DNS to
              update, then select DNS record and verify. Either verification
              method is sufficient.
            </p>
          </details>
        </li>
        <li>
          <h3>Install and check the tracker</h3>
          <p>
            Enter your public HTTPS PulseTrack API address. Copy the generated
            snippet and add it once to {g.script}. Deploy and open your site on
            another device. Click Check installation and confirm a new view for
            today in Pages.
          </p>
          <img
            src="/guide-flow.svg"
            alt="A visitor opens your site, tracker.js posts an event, and a page view appears in PulseTrack"
          />
        </li>
      </ol>
    </section>
  );
}

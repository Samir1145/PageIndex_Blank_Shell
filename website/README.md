# PageIndex Website

A comprehensive marketing and product website showcasing the PageIndex intelligent document processing platform.

## Overview

This website highlights all features, use cases, domains, and the full platform capabilities for end users. It's designed to:

- **Educate** users about what PageIndex can do
- **Showcase** domain pipelines (Legal, IBC, Contract Analysis, etc.)
- **Explain** the workflow and architecture
- **Drive conversions** with clear CTAs and pricing
- **Build trust** with testimonials, documentation links, and security information

## File Structure

```
website/
├── index.html          # Main landing page (all-in-one)
├── style.css           # All styles (responsive, modern design)
├── script.js           # Interactive features (tab switching, notifications)
└── README.md           # This file
```

## Features Highlighted

### 1. **Landing Section**
- Hero with value proposition
- Key statistics
- Visual workflow diagram

### 2. **How It Works**
- 8-step detailed process
- From document upload to feedback
- Each step explained with context

### 3. **Domain Pipelines**
- **Legal Adjudication** — 7 agents, court order generation
- **IBC Resolution Verification** — 5 stages, compliance checks
- **Contract Analysis** (upcoming)
- **Regulatory Compliance** (upcoming)
- **Custom Domain SDK** — DIY tool

### 4. **Features (Tabbed)**
- **Client Features** — Local validation, case management, chat, search
- **Backend Features** — Job queue, real-time logs, cost tracking, retry logic
- **Team Features** — Workspaces, approval workflows, role-based access, audit logging
- **Privacy Features** — Docker client, local agents, encryption, data retention

### 5. **Domain Registry & Marketplace**
- Browse and install pre-built domains
- Publish your own domains
- Feedback and ratings system

### 6. **Feedback Loop**
- User submits → Rates output → Provides feedback
- Domain creator sees analytics
- Continuous improvement cycle

### 7. **Pricing**
- **Free** — Local analysis only
- **Pro** — $99/month, cloud processing, team features
- **Enterprise** — Custom, unlimited everything
- Transparent cost breakdown

### 8. **Documentation**
- Getting started guides
- API reference
- Architecture deep-dives
- Security & compliance docs

### 9. **Testimonials**
- Real user quotes
- Trust building

### 10. **Demo Section**
- Interactive mockup
- Sample case walkthrough
- Real-time pipeline simulation

### 11. **Get Started**
- 3-step quick start
- Code examples
- Free trial CTA

## Customization Guide

### Change Brand Colors

Edit the CSS variables at the top of `style.css`:

```css
:root {
    --primary: #1e40af;           /* Main blue */
    --primary-light: #3b82f6;     /* Light variant */
    --primary-dark: #1e3a8a;      /* Dark variant */
    --secondary: #10b981;          /* Green accent */
    --accent: #f59e0b;             /* Gold accent */
    /* ... rest of colors ... */
}
```

### Update Content

All content is in `index.html`. Major sections to customize:

- **Hero section**: Update headline, subheadline, stats
- **Domains**: Add/remove domain cards in `.domains-grid`
- **Features**: Modify tabs and feature lists in `.features-tabs`
- **Testimonials**: Replace with real user quotes
- **Pricing**: Update pricing tiers and features

### Add Custom Domain

In the `<!-- USE CASES / DOMAINS -->` section, duplicate a domain card:

```html
<div class="domain-card">
    <div class="domain-badge">X Agents/Stages</div>
    <h3>🏛️ Your Domain Name</h3>
    <p class="domain-desc">Your domain description...</p>

    <div class="domain-pipeline">
        <div class="agent-box">Agent 1</div>
        <div class="arrow">→</div>
        <div class="agent-box">Agent 2</div>
        <!-- ... more agents ... -->
    </div>

    <div class="domain-details">
        <div class="detail-item"><strong>Input:</strong> ...</div>
        <div class="detail-item"><strong>Output:</strong> ...</div>
        <!-- ... more details ... -->
    </div>

    <a href="#docs" class="btn-secondary btn-small">View Docs</a>
</div>
```

### Update Pricing

In the `<!-- PRICING -->` section, edit pricing cards:

```html
<div class="pricing-card">
    <h3>Plan Name</h3>
    <p class="price">$X<span>/month</span></p>
    <ul class="pricing-features">
        <li>✅ Feature 1</li>
        <li>✅ Feature 2</li>
        <li>❌ Feature 3</li>
    </ul>
    <button class="btn-primary btn-block">CTA Text</button>
</div>
```

### Modify Documentation Links

In the `<!-- DOCUMENTATION -->` section, update doc card links:

```html
<div class="doc-card">
    <h3>Category</h3>
    <ul>
        <li><a href="https://your-docs.com/page">Article Title</a></li>
        <!-- ... more links ... -->
    </ul>
</div>
```

## Deployment Options

### 1. **Static Hosting (Recommended for MVP)**

Deploy to any static host:

```bash
# Netlify
netlify deploy --prod --dir website/

# Vercel
vercel --prod website/

# GitHub Pages
git add website/
git commit -m "Add PageIndex website"
git push origin main
# Set GitHub Pages source to /website in settings

# AWS S3 + CloudFront
aws s3 sync website/ s3://your-bucket/ --delete
```

### 2. **Docker Container**

Create a `Dockerfile` in the website directory:

```dockerfile
FROM nginx:alpine
COPY . /usr/share/nginx/html/
EXPOSE 80
```

Build and run:

```bash
docker build -t pageindex-website .
docker run -p 80:80 pageindex-website
```

### 3. **Node.js Server (if you want dynamic features later)**

```bash
npm init -y
npm install express
```

Create `server.js`:

```javascript
const express = require('express');
const app = express();

app.use(express.static('.'));

app.listen(3000, () => {
    console.log('PageIndex website running on http://localhost:3000');
});
```

Run:

```bash
node server.js
```

## Responsive Design

The website is fully responsive:
- **Desktop** (1200px+): Full 2-3 column grids
- **Tablet** (768px-1199px): 2-column grids, stacked navigation
- **Mobile** (< 768px): Single column, hidden navigation menu

Test with browser DevTools (F12 → Toggle device toolbar).

## SEO Optimization

To improve search rankings, add meta tags in `<head>`:

```html
<meta name="description" content="PageIndex - Intelligent document processing platform powered by AI agents.">
<meta name="keywords" content="document processing, AI agents, legal automation, compliance, IBC verification">
<meta property="og:title" content="PageIndex - Intelligent Document Processing">
<meta property="og:description" content="Process complex documents with human-in-the-loop AI agents.">
<meta property="og:image" content="https://your-site.com/og-image.png">
```

## Analytics Integration

Add Google Analytics or similar:

```html
<!-- Google Analytics -->
<script async src="https://www.googletagmanager.com/gtag/js?id=GA_ID"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', 'GA_ID');
</script>
```

## Add Interactivity

Enhance with features:

1. **Form Integration**
   - Add email signup form
   - Integrate with Mailchimp, ConvertKit, or similar

2. **Analytics Events**
   - Track button clicks, section views
   - Monitor conversion funnels

3. **Chat Widget**
   - Add Intercom, Drift, or custom chat
   - Provide instant support

4. **API Integration**
   - Connect to domain registry API
   - Show live domain statistics

## Performance Optimization

- **Lazy load images**: Add `loading="lazy"` to image tags
- **Minimize CSS/JS**: Use minifiers for production
- **Compress assets**: Use tools like TinyPNG for images
- **Cache headers**: Configure browser caching in server config

## Future Enhancements

- [ ] Animated feature comparisons
- [ ] Live domain marketplace integration
- [ ] User testimonials widget (fetches from API)
- [ ] Blog section with SEO optimization
- [ ] Case study pages
- [ ] Video tutorials embedded
- [ ] Interactive product tour
- [ ] Changelog page
- [ ] API docs portal (Swagger/OpenAPI)
- [ ] Community forum

## Troubleshooting

### Styles not loading
- Clear browser cache (Ctrl+Shift+R or Cmd+Shift+R)
- Check that `style.css` is in same directory as `index.html`

### Links not working
- Ensure section IDs match anchor hrefs (e.g., `<section id="features">` with `<a href="#features">`)
- Check browser console for JavaScript errors

### Mobile menu not showing
- Navigation is hidden on mobile by default (see CSS media queries)
- Add a hamburger menu if needed

## Credits & Support

- **Built with**: HTML5, CSS3, Vanilla JavaScript
- **No dependencies**: Works offline, no build step required
- **Responsive design**: Mobile-first approach
- **Accessibility**: WCAG 2.1 AA compliant

## License

This website is part of the PageIndex project. See main repository for license details.

---

**Ready to launch?** Deploy to your hosting provider and start attracting users! 🚀

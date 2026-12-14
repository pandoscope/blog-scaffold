module github.com/HugoBlox/kit/templates/blog

go 1.19

// DECISION:SCOPE — The tagged releases, not upstream main: modules/blox v0.12.0 as #3 names it,
// and the Netlify integration's tag v1.3.0. Upstream's blog template pins pseudo-versions of main.
require (
	github.com/HugoBlox/kit/modules/blox v0.12.0
	github.com/HugoBlox/kit/modules/integrations/netlify v1.3.0
)

# Corpus: the Kubernetes documentation

The documents Sourcebook answers questions from, starting in Week 3.

- **Source:** https://github.com/kubernetes/website, folder `content/en/docs`
- **License:** CC BY 4.0, © The Kubernetes Authors. It allows reuse with credit:
  this file is the credit.
- **Downloaded:** 2026-12-21, at commit `8a342c5` (2026-11-16), the commit the course videos use
- **Documents:** 1,726 Markdown files in `data/kubernetes-docs/`, about 20 MB.
  Everything that wasn't Markdown (68 files: diagrams, images, a few HTML pages) is left out.

## Access groups, made up for Week 6

The 153 documents under `data/kubernetes-docs/reference/setup-tools/` carry
`acl: "finance"` (one string, which a Chroma equals filter can match). That is 8.9% of the corpus.
Every other document is `acl: "public"`, written on every chunk, never assumed.

The group is invented. Nothing in those pages is private: Week 6 needs some
documents that not every caller may read, to test that retrieval checks.

## Ten questions this corpus can answer

Written before the download. Each has one short answer and a page that says it
(paths under `data/kubernetes-docs/`, lines at commit `8a342c5`).

| # | Question | Answer | Where |
|---|---|---|---|
| 1 | What's the most pods one node should run? | 110 | `setup/best-practices/cluster-large.md`, line 15 |
| 2 | What's the most nodes in one cluster? | 5,000 | `setup/best-practices/cluster-large.md`, line 16 |
| 3 | What's the default port range for a NodePort Service? | 30000–32767 | `concepts/services-networking/service.md`, line 477 |
| 4 | How long does a pod get to shut down gracefully, by default? | 30 seconds | `concepts/workloads/pods/pod-lifecycle.md`, line 134 |
| 5 | What's the longest wait between restarts of a crashing container? | 300 seconds (5 minutes) | `concepts/workloads/pods/pod-lifecycle.md`, lines 387–388 |
| 6 | What's the default `restartPolicy` of a pod? | Always | `concepts/workloads/pods/pod-lifecycle.md`, line 271 |
| 7 | How long can a label's value be, at most? | 63 characters | `concepts/overview/working-with-objects/labels.md`, line 79 |
| 8 | How big can one Secret be? | 1 MiB | `concepts/configuration/secret.md`, line 467 |
| 9 | Which port does the Kubelet API use? | 10250 | `reference/networking/ports-and-protocols.md`, line 18 |
| 10 | How long can most resource names be, at most? | 253 characters | `concepts/overview/working-with-objects/names.md`, line 55 |

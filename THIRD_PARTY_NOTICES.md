# Third-party notices

Crosscheck's own code is Apache-2.0 (see `LICENSE`). This file discloses everything
third-party that the repository bundles or depends on, as required for open-source disclosure
("all third-party components and external code are clearly credited and disclosed").

No third-party source code was copied into `src/`. The project uses the libraries below
as dependencies and bundles three fonts.

## Bundled fonts

The web UI bundles unmodified WOFF2 files from Google Fonts in
`web/assets/fonts/files/`. All three are licensed under the **SIL Open Font License 1.1**
(full text below).

| Font | Copyright | Used for |
| --- | --- | --- |
| Fraunces | Copyright 2020 The Fraunces Project Authors (github.com/undercasetype/Fraunces) | display and verdicts |
| Inter | Copyright 2016 The Inter Project Authors (https://github.com/rsms/inter) | body and UI |
| IBM Plex Mono | Copyright 2017 IBM Corp. All rights reserved. | evidence, SQL and numbers |

### SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide development of
collaborative font projects, to support the font creation efforts of academic and
linguistic communities, and to provide a free and open framework in which fonts may be
shared and improved in partnership with others.

The OFL allows the licensed fonts to be used, studied, modified and redistributed freely
as long as they are not sold by themselves. The fonts, including any derivative works, can
be bundled, embedded, redistributed and/or sold with any software provided that any
reserved names are not used by derivative works. The fonts and derivatives, however,
cannot be released under any other type of license. The requirement for fonts to remain
under this license does not apply to any document created using the fonts or their
derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright Holder(s) under this
license and clearly marked as such. This may include source files, build scripts and
documentation.

"Reserved Font Name" refers to any names specified as such after the copyright
statement(s).

"Original Version" refers to the collection of Font Software components as distributed by
the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting, or substituting --
in part or in whole -- any of the components of the Original Version, by changing formats
or by porting the Font Software to a new environment.

"Author" refers to any designer, engineer, programmer, technical writer or other person who
contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining a copy of the Font
Software, to use, study, copy, merge, embed, modify, redistribute, and sell modified and
unmodified copies of the Font Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components, in Original or Modified
Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled, redistributed and/or
sold with any software, provided that each copy contains the above copyright notice and
this license. These can be included either as stand-alone text files, human-readable
headers or in the appropriate machine-readable metadata fields within text or binary files
as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font Name(s) unless
explicit written permission is granted by the corresponding Copyright Holder. This
restriction only applies to the primary font name as presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font Software shall not
be used to promote, endorse or advertise any Modified Version, except to acknowledge the
contribution(s) of the Copyright Holder(s) and the Author(s) or with their explicit
written permission.

5) The Font Software, modified or unmodified, in part or in whole, must be distributed
entirely under this license, and must not be distributed under any other license. The
requirement for fonts to remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR
PURPOSE AND NONINFRINGEMENT OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT
SHALL THE COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, INCLUDING
ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL DAMAGES, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF THE USE OR INABILITY TO USE THE FONT
SOFTWARE OR FROM OTHER DEALINGS IN THE FONT SOFTWARE.

## Python dependencies

Direct dependencies only; the complete resolved set is pinned in `uv.lock` and each
package ships its own license metadata.

| Package | License | Role |
| --- | --- | --- |
| fastapi | MIT | HTTP API |
| uvicorn | BSD-3-Clause | ASGI server |
| pydantic | MIT | agent output contracts |
| httpx | BSD-3-Clause | model gateway and SDK |
| python-multipart | Apache-2.0 | dataset uploads |
| pytest | MIT | tests (dev) |
| pytest-cov | MIT | coverage (dev) |
| duckdb | MIT | cross-engine differential tests (dev); optional DuckDB source (`duckdb` extra) |
| cryptography | Apache-2.0 OR BSD-3-Clause | optional Ed25519 receipt signing (`signing` extra) |
| pycparser | BSD-3-Clause | transitive dependency of cryptography |
| ruff | MIT | lint (dev) |
| mypy | MIT | types (dev) |

## Data

`data/demo/` and `data/demo-saas/` are synthetic warehouses generated by this
repository's own code (`demo_dataset`, `demo_saas_dataset`) with fixed seeds. They contain
no real people, companies or transactions, and no third-party data.

## Video

The demo video's narration is synthesized with edge-tts; it contains no third-party music
or trademarks.

"""Five messy signatures for the extractor. Every person, company and address is made up:
.example domains are reserved, and +44 7700 900xxx / 555-01xx are set aside for fiction."""

NO_NUMBER = """\
--
Ines Moreau | Customer Success
Quillstone · ines@quillstone.example
Sent from my phone, please excuse typos"""

EXTENSION = """\
Thanks,
Bram de Vries
Facilities Coordinator, Westbrook Clinics
bram.devries@westbrookclinics.example
ext. 2093"""

TYPO = """\
Cheers,
Kenji Watanabe
Founder, Cedar Loop Analytics
kenji.watanabe@cedarloop,example
303-555-0187"""

TWO_NUMBERS = """\
Talk Tuesday.

Sofia Marchetti
Procurement Lead, Ashby & Crane Supply
sofia.marchetti@ashbycrane.example
Office: +44 7700 900614
Mobile: +44 7700 900652"""

THREAD = """\
Can you add him?
Priyanka

---------- Forwarded message ----------
From: Owen Callaghan <owen.callaghan@greywater.example>
Subject: Re: renewal for 25 licences

Thanks Hana, that's fine by us. Please send the order form.
Owen

On Tue, Hana Sato <hana.sato@brightfern.example> wrote:
> Owen, the renewal quote is attached. Ring me if you have questions.
>
> Hana Sato
> Senior Account Manager, Brightfern Software
> +44 7700 900375"""

SIGNATURES = {
    "no-number": NO_NUMBER,
    "extension": EXTENSION,
    "typo": TYPO,
    "two-numbers": TWO_NUMBERS,
    "thread": THREAD,
}

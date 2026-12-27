from PySide6.QtWidgets import QTextBrowser

HELP = """
<h1>FT-891 Commander Help</h1>
<h2>First-time setup</h2><ol>
<li>In <b>Settings</b>, enter your callsign and grid, choose the CAT port, and choose all four audio devices. Save.</li>
<li>Click <b>Connect</b>.</li>
<li>In <b>Radio Menus</b>, make a backup, then click <b>Set up for SignaLink</b>.</li>
<li>Click <b>Start voice audio</b>. You should hear the radio in your headset.</li>
<li>Test transmit at low power into a dummy load.</li></ol>

<h2>Controls</h2><ul>
<li>Hold <b>PTT</b> or <b>F12</b> to talk. Tick Latch for click-on, click-off.</li>
<li>Scroll over a frequency digit to tune. Double-click to type a frequency.</li>
<li>Click the waterfall to tune the radio.</li></ul>

<h2>Tuning with the AT-100ProII</h2>
<p>Check that the frequency is clear and click <b>TUNE</b>. The app sends a low-power RTTY carrier.
Press the tuner's Tune button, wait for it to finish, then click TUNE again.
Your mode, frequency and power are restored. Transmission stops automatically at the time limit.</p>

<h2>The radio will not connect</h2><ul>
<li>The FT-891 creates two COM ports. Use the <b>Enhanced</b> port, not Standard.</li>
<li>Match the baud rate to radio menu 05-06 CAT RATE.</li>
<li>Close FLRIG, WSJT-X direct CAT, HRD and other programs using the port.</li>
<li>Install the Silicon Labs CP210x driver if no port is shown.</li></ul>

<h2>Nobody hears my voice</h2><ul>
<li>SSB MIC SELECT (11-05) must be REAR for SignaLink audio.</li>
<li>Check that the Mic bar moves, then turn up the SignaLink TX knob slowly.</li>
<li>Allow desktop apps to use the microphone in Windows Privacy settings.</li>
<li>Keep ALC moderate. Excess gain causes distortion.</li></ul>

<h2>I cannot hear the radio</h2><ul>
<li>Turn up the SignaLink RX knob and check the headphone selection.</li>
<li>The radio's speaker volume normally does not control the rear audio level.</li>
<li>Voice audio stops automatically in DATA modes.</li></ul>

<h2>The radio transmits by itself or stays keyed</h2><ul>
<li>The SignaLink keys whenever it receives sound. It must <b>not</b> be the Windows default output device.</li>
<li>Turn the SignaLink DLY knob fully counter-clockwise.</li>
<li>In an emergency, switch the SignaLink off or power off the radio.</li>
<li>Set the radio's own TX TOT menu (05-14) as a backup timer.</li></ul>

<h2>RF feedback or USB disconnects when transmitting</h2>
<p>Reduce power, add ferrite chokes to USB and audio cables, and check grounding and antenna SWR.</p>

<h2>The waterfall is blank or clicks do nothing</h2><ul>
<li>That receiver may be full or offline. Click <b>Find a receiver</b>, open one, then <b>Use current page</b>.</li>
<li>Only KiwiSDR receivers support click-to-tune. Most cover up to 30 MHz, so not 6 m.</li>
<li>It shows signals at the receiver's location. Choose one near you.</li></ul>

<h2>WSJT-X</h2><ul>
<li>Settings, Radio: Rig <b>Hamlib NET rigctl</b>; Network Server <b>127.0.0.1:4532</b>; PTT <b>CAT</b>; Mode <b>Data/Pkt</b>; Split <b>None</b> or <b>Fake It</b>.</li>
<li>Settings, Audio: SignaLink (USB Audio CODEC) for input and output.</li>
<li>Settings, Reporting: UDP server <b>127.0.0.1</b>, port <b>2237</b>; tick <b>Accept UDP requests</b>.</li>
<li>Connect this app before opening WSJT-X. Contacts logged in WSJT-X appear here.</li></ul>

<h2>QRZ upload fails</h2>
<p>Use the API key from your QRZ Logbook settings, not your password. QRZ may require a paid subscription for API access.
The logbook callsign must match your Station Callsign. ADIF export always works.</p>
"""


class HelpTab(QTextBrowser):
    def __init__(self):
        super().__init__()
        self.setHtml(HELP)
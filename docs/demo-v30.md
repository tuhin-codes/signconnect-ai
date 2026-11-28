# Demonstrate SignConnect V3.0

All the clips named below ship with the prototype and come from attributed Amrita or INCLUDE recordings.

1. Open Sign dictionary. Choose Telugu in the header and search **ఆసుపత్రి** to play the included Hospital recording. In Text to sign, play **Hello, thank you** or choose Hindi and play **डॉक्टर बस**. The sequence shows isolated signs in the order entered.
2. In the Sign workspace, choose **On device · V2.5 legacy**, enable the experiment and upload `source/public/signs/SORRY.mp4`. Verify the suggested gloss or type a correction, then choose **Confirm and add to draft**. Add another entry with the manual input if desired.
3. Review the preview and edit entries as needed. Choose **Speak draft** to use local voices, or **Save message** to store the text in the session conversation. Neither reviewing nor confirming speaks the message automatically.
4. To show an abstention, select V2.6 on-device and submit the same Sorry clip. When the experiment reports an unknown sign, type a correction or skip it. Check that the draft stays unchanged after skipping.
5. To demonstrate the optional backend, start the combined deployment, choose **Server · OpenHands experiment**, opt in to video processing, and upload `source/public/signs/FISH.mp4`. Review the suggestion before confirming. The same Fish clip produced an incorrect suggestion in automatic camera replay. Treat this as an experimental live-path demonstration.
6. For voice-to-sign, select the spoken language, grant permission for the browser speech provider and review the resulting transcript before playing. Use the typed path if speech recognition or the device voice is unavailable. For the optional 3D feature, enable the avatar build option and play Hello in avatar preview mode.

Open the Settings and privacy panel to explain same-origin on-device inference, server video consent and session-only conversation history. Physical-device recognition and speech accuracy remain unverified.

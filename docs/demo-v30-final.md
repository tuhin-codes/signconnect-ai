# SignConnect V3.0 demonstration

Allow about eight minutes. Start with the [public demo](https://signconnect-v3-demo.purpleanchovy4.chatgpt.site/) in a current browser. For the optional server or avatar segments, use the downloaded V3.0 release. No credentials or camera permission are needed for the public walkthrough through step 4.

## 1. Search the recorded dictionary

Open **Sign dictionary**. With no filter, the page reports **103 recordings found**. Search for **Hospital**, **अस्पताल**, or **ఆసుపత్రి**. Each finds the same credited INCLUDE recording. Select Hospital and play it. Change the header language to Hindi or Telugu to show the localized label. Clear the search and choose **Places** to demonstrate category filtering. The alternate Hello sample adds a second recording of one gloss, for 104 bundled clips.

## 2. Convert text into isolated-sign playback

Open **Text to sign**, choose a language, and enter one of these sets:

| Language | Input | Expected playback |
| --- | --- | --- |
| English | `Hello, thank you` | Hello followed by Thank you |
| Hindi | `डॉक्टर बस` | Doctor followed by Bus |
| Telugu | `నమస్తే ధన్యవాదాలు` | Hello followed by Thank you |

Use **Pause**, **Resume**, **Stop**, and reduced playback speed to show the controls. In English, enter `Hello, thank you, unsupported`. The app identifies the unmatched token and asks whether to play the matched signs. The word clips are shown in input order. They do not demonstrate ISL sentence grammar.

## 3. Demonstrate voice-to-sign with an actual device

Use a browser that exposes its speech recognition service. Select one language, open **Voice to sign**, read the consent text, and deliberately enable the microphone. Say the example from step 2. The user must review and, if necessary, edit the result before playing any signs. Test English, Hindi, and Telugu separately if the browser and device support them. If the speech provider is unavailable or permission is denied, show the typed path. This is a genuine device-dependent flow. The release audit tested the browser API adapters with controlled transcripts, so a browser that passes that test may still lack a working microphone, provider, or locale.

## 4. Build and review a message

Under **Message builder**, add `Hello`. Switch to Telugu and add `ధన్యవాదాలు`. Edit one draft entry or remove it, then show the combined preview. If both installed local voices exist, click **Speak draft** to hear the reviewed text. Click **Save message**, confirm the text appears in the conversation, and show **Clear history**. Text remains usable when local speech is unavailable. No recognition suggestion is spoken automatically.

## 5. Show genuine on-device recognition and abstention

Extract the release, run `node start.mjs`, and open the local URL. Use the included video files as input:

| Model and input | Observed during audit | What to demonstrate |
| --- | --- | --- |
| V2.6, `source/public/signs/HELLO.mp4` | Hello suggestion | Review the result and explicitly select **Confirm and add to draft**. The draft contains Hello and stays silent until speech is requested. |
| V2.6, `source/public/signs/SORRY.mp4` | Unknown sign | Select **Skip sign** and confirm the draft is unchanged. Repeat and enter a manual correction to show the fallback. |
| V2.5, `source/public/signs/SORRY.mp4` | Sorry suggestion | Compare the supported vocabulary between experiments. Changing a model ends the previous session. |

To start, choose the model in **Sign to text & speech**, enable the experiment, and use **Recognize a local video clip**. The same on-device paths also passed Chromium tests with a virtual camera replaying real Hello and Sorry recordings. A physical-camera demonstration belongs to the checklist. If a real model displays a different result, show the error, correct it, and keep the message silent until confirmed.

## 6. Optional server and avatar

The public demo contains the static frontend. For the server, follow V3.0’s deployment guide. Select **Server · OpenHands experiment**, opt in to transmitting the selected clip, and upload `source/public/signs/FISH.mp4`. The audit recognized this saved clip as Fish. The same model mislabeled a camera replay, so treat camera output as a demonstration of review and correction. The app only offers alternative choices if the returned candidates contain them; selecting alternatives was tested with a controlled API response, independently of accuracy.

The avatar preview requires a local build with `VITE_ENABLE_AVATAR_PREVIEW=1`. Choose **3D avatar preview** under Display and play Hello. The browser test verified rendering and animation completion. The inherited animation has no verified ISL interpretation and is absent from the public deployment.

# Hospital Watch (W1 · Apple Watch companion)

A watchOS app that sends heart rate (live workout session during a shift), an SOS button and fall detection to the
Hospital SDK bridge as DeviceLink ready readings (`app` profile). Register the watch in «Устройства» as kind
`watch` with identity `app:<Device ID>` and assign it to a staff member or a patient.

Build on a Mac with Xcode: install XcodeGen, run `xcodegen generate` in this folder, open `HospitalWatch.xcodeproj`,
set your team, run on a watch paired with an iPhone. Fall detection needs Apple's fall-detection entitlement
(request it from Apple); without it the SOS button still works.

Limits: no room presence (watchOS cannot advertise to BLE gateways — use a badge or tag); continuous heart rate
drains the battery during long shifts; synthetic or bench data only until the pilot admission (H09).
Status: source only, not built or run.

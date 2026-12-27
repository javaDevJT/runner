# What can remain after an incomplete registration

The proof returns the stop reason and two optional file results. An absent result means that save was never reached. The source removes an existing file, saves the new object and requests the hidden attribute. An attribute error therefore occurs after a write returned successfully. A write exception makes no guarantee about partial bytes on the filesystem.

Only a valid [authorization reply](../registration_reply/README.md) reaches the credential store. The legacy probe loads credentials with alternate authorization disabled. Its connect and pool lookup use the clock-error filter only for the VSS OAuth exception type and a case-sensitive message fragment. Credential loading takes place outside that filter. Admin and V2 flows bypass this probe.

After a successful probe or bypass, the work folder and monitor socket are read before saving settings. Linux then reads the service template, substitutes the service description and name, writes `svc.sh` in UTF-8 without a byte-order mark and requests mode `755`. The service tuple records a write attempt, a chmod attempt and full success. This last step can fail after both configuration files were saved. The model describes the original order and does not require a replacement to delete a file before atomically replacing it.

# Bindsight website appearance

Edit the public styling, navigation script, image and fonts in `presentation/`. The GitHub Pages content continues to come from the Bindsight repository. The wrapped site has an independent build and release, which retains its existing address and the fixed upstream.

Use a pull request to main for these changes. The release must be based on the latest passing main push for the same files. Only the assets under presentation are copied. The production relay and its tests remain in the existing Site. Before publication, rebuild its worker with Node, test its presentation module and check that the source URL has not changed. A failed gate preserves the previous deployment.

"""Where charging stations connect, over OCPP 1.6, 2.0.1 and 2.1: `python -m chargeweave.gateway`.

It runs as its own process, so that chargers stay connected while the API is updated. The versions
differ much in how they say things; v16.py and v201.py turn both into the same events.
"""

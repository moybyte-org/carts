# Moy Party Pack

Wireless party games for up to eight players on Moybyte consoles: Quiz
Buzzer & Scoreboard, Quick-Draw Reaction and Moy Hurdle Sprint. MIT, see
[LICENSE.txt](LICENSE.txt).

One console hosts the party and the other players join it over ESP-NOW:
from another console, a browser on a console's page, or a Zero in Zero
Button Mode (Moybyte's `device/zero_button.py`: triple-tap its BOOT button),
whose one button is that player's button and whose LED the host lights.

The cart is `main.lua` over its sprite sheet (`sprites.moygfx`) and sounds
(`sounds.json`). Its radio frames (port 42, magic `MP`) are the ones Zero
Button Mode speaks, so a change to them changes that too.

==========================
Unstructured documentation
==========================

This file holds concepts for documentation.



===========
Short intro
===========

Hyperion is python package, designed by researchers (for researchers) with the purpose to:

- control devices in a laboratory environment
- combine and automate multiple devices to perform complex measurements
- create graphical user interfaces (GUI) for devices and measurements to control them and to visualize collected data

Hyperion uses a strong separation of layers, i.e. lower level layers are agnostic of higher layers and can be used independently. This means that devices can be used independently without GUI and also measurements can be used without the GUI.

The Hyperion GUI is designed to be very modular and flexible. After creating a GUI to perform measurements involving multiple devices it's very easy to modify it (change order of operation, add/remove devices)

Caveats:

- Hyperion is designed to be used with python version 3.7 or later.
- It is in active development and may change.
- It is created by researchers, not by software engineers.
- Currently the devices included are mostly limited to those found in the (optics) lab of the original developers, but it could be expanded with any type of hardware.
- Without prior knowledge of python this package is probably very challenging to use. Having experience with object oriented programming would also be beneficial but can probably be learned while using the package.
- The GUI layers use PyQt and PyQtGraph. Previous experience with those would be beneficial but can probably be learned while using the package.

(If in the end it's not clear from the table of content what information can be found where, we can add a very brief description here that tells you where to find what info)

=====================================================================
Brief description of layers / core concepts and how they tie together
=====================================================================


To make full use of Hyperion it is important to understand and adhere to the layered structure.

First there is a strong separation of graphical user interface (GUI) from the rest. Our philosophy is that everything should first work separately. The GUI can be added "on top".

Next we use a further separation of layers:

- controller: takes care of hardware communication with a device

- instrument: an abstraction layer on top of a controller. The purpose of an instrument is to:
	- Add more functionality
	- Add Pint units (LINK)
	- Make it easier to exchange hardware without affecting the layers above: very similar devices might have their own controller but use the same instrument. For devices that are less similar but you might want to exchange the instruments could be written to behave very similar (have the same methods and properties) such that it is still possible to swap it out without affecting the higher layers.

- instrument view/gui: A class that takes an instrument as input and creates a control GUI for this device. It can also take graphical output gui as input for visualizing data.

- graphView / output_view / output_gui / visualization_gui: a class used to diseply data (by an instrument or

- experiment:

- config file:

- measurements:
- actions?:


=============================================================
Detailed description of each class layer (and other concepts)
=============================================================

----------
Controller
----------

Mandatory argument "settings"

A controller should have a method "initalize" that establishes a connection with a device. This method should NOT be called from __init__
should not initialize immediately upon creation. The initialize method is called by the instrument.


controller template with extra explanatory comments:

.. literalinclude:: ../../hyperion/controller/controller_template.py
    :language: python






----------
Instrument
----------

Mandatory argument "settings"

An instrument should "initalize" upon instantiation. This could be done immediately in __init__ but the recommended way is to do it in a separate initialize method and call that from __init__

...


---------------------
Instrument view / gui
---------------------

...

--------------------------------------------------------
graphView / output_view / output_gui / visualization_gui
--------------------------------------------------------

...

--------------------------
Experiment and config file
--------------------------

...

------------------------
Measurements and actions
------------------------

...

---------
GUI stuff
---------

...



...
...
...
...
...
...


============================
Getting started / Installing
============================

This package can be obtained by cloning or downloading the repository from gitlab.
You could choose to obtain the develop branch, which will include the most recent additions and improvements, but may occasionally contain bugs:
https://gitlab.com/nanooptics-code/hyperion/-/tree/develop

You could also choose to obtain the master branch, which lags behind the develop branch but is supposed to be more stable (although during early rapid development the master branch will still frequently contain bugs):
https://gitlab.com/nanooptics-code/hyperion/-/tree/master

As a general advice we strongly recommend using environments for your project, but this is not required. Environments can be made with conda or with virtualenv.
To be more certain of having
If you're familiar with Git ( https://git-scm.com/  ) you could clone the branch. Or you could also download and extract it.

After cloning or downloading, navigate to the directory of the hyperion repository (this is "outer" hyperion directory where setup.py resides). And activate you're environment if you use one.
To install the package and its dependencies type:

pip install .

Or if you want to be able to make modifications to hyperion without having to re-install it:

pip install -e .

Installing all the dependencies may take some time.
To give it a quick test, try:

python examples\example_project_with_automated_scanning\start_gui.py


==========================
Getting started / Examples
==========================

?


=========
Reference
=========

All the in-code documentation


========================
Contributing to hyperion
========================

What to keep in mind when writing hyperion classes and how to add them to hyperion.
Please do


=======================
Glossary / Nomenclature
=======================

??? Short description of terms used throughout the code and documentation:



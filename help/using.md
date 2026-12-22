# Using Plate Curve Grapher

This program allows pencil-and-paper style load-line analysis on a computer. You
will need a scan of the {anode} curve graph for the {device_name} type you wish
to work with. The program allows you to mark the axes on the graph, define DC
and AC load lines, and select an operating point. The program makes calculations
based on your input for the graph and displays results (including {device_name}
characteristics at the operating point) in the panel to the right of the
graph. Further calculations (such as distortion estimation) are available if the
tangents to the grid voltage curves are defined by the user.

## Getting an image ready for use

Given a scan of {a_device_name} data sheet that has a graph of {anode} current
vs. {anode} voltage, load the scan into an image viewer program or web browser
and zoom in so the graph is large on your screen. Use the screenshot capability
of your operating system to select the full graph and any important text around
it. Usually there is a screenshot command that allows selecting a region using
the mouse pointer. Alternatively an image editing program could be used. You can
choose where to save the result, but the `data/graphs` directory is the standard
location, which will open when you are ready to import an image. (Directories
named in this guide are inside this application's directory.) PNG files are a
good choice for a format of the image, but other image file types are supported
also.

## Importing an image

From the **File** menu, select **Import graph image** and select an image file.
You will need to indicate if the curves are for a triode (or triode-connected
pentode), or for a pentode. Later calculations depend on this.

## Define the axes, and other data

The axes must be defined in the program by overlaying the axes on the scan in
order for the program to work with the graph correctly. From the **Graph** menu
(or context menu on the graph), select **Define axes**. You'll be zoomed towards
the lower-left corner. Select the origin point with the cross-hairs as
accurately as you can. You will then be zoomed to the far end of the X axis and
then the Y axis to select the far end of those as well, and you will be prompted
to enter the value on each axis (based on the printed legend on the graph).

You may zoom and pan as needed to help you select the points. After the
points are entered, you may move them if the axes do not line up well with the
image. The program's Y axis must be placed at right angles to the X axis, and
sometimes you must iterate to get a good fit of the program's axes to the
scanned graph. Some of the hand-drawn graphs from the {device_name} era may have a
less-square grid at the end of the axis, in which case you may be better off
defining the end of the axis at another point.

You may also (via **Electrical limits** from the Graph menu or right-click menu on
the graph) set electrical limits for max {anode} dissipation, voltage and
current, as well as the voltage at which grid current starts. The latter
quantity may be used for considering where valid distortion calculations may be
made on the graph, so is worthwhile to add if the data sheet provides it. The
others only provide warnings if an operating point exceeds any of them. Any of
the limits are optional to provide, and can be added at later steps.

The axes and any of the limit lines may be shown or hidden via the **Graph → Visibility**
menu (or right click menu).

## Labels

At any time, you may add a label anywhere on the graph by right-clicking and
selecting **Add label here**. Labels may be moved (click and hold, drag), and
some of their display characteristics may be changed.

## Template files

You may find template files useful after defining axes and limits. Select
**File → Save as Template** to save a template. Select **File → Load graph template** to load
a previously saved template. A template can be saved at any stage of the process;
depending on your workflow you might want just axes and limits, or maybe a
load already defined if you are trying multiple operating points. Templates are
saved by default in the `data/templates` directory.

## Load Lines

A DC load line may be defined (under **Load Line → Draw DC Load Line**) either as a
resistive load line (**Resistor Loaded**) or a constant-current load line
(**Constant Current**). Resistive load lines may be
further defined either by providing a supply voltage and {a_anode} resistor, or
by also providing a cathode resistor.

## Operating Point

If the cathode resistor has been provided, the operating point has been fixed,
but is not yet known to the program until the grid voltage tangents are defined.
Otherwise, you may select an operating point, which will then define the cathode
resistor. You may select a new operating point if you wish, but only one may be
defined in each graph instance. As you add more to the graph, such as an AC load
line, the operating point will be fixed.

At this point you have the option of working with the DC load line (by defining
grid tangents, see [Grid Tangents](#grid-tangents)). Or you could define an AC load line.

## AC Load Line

Select **Load Line → AC load line** to define an AC load line by entering the
AC load resistance.

## Grid Tangents

You may define grid voltage curve tangents on the graph to allow further
calculations (including swing and distortion). The tangents define the slope of
the grid voltage curves at points along a load line allowing calculating the
{device_name} characteristics and distortion. The most important tangents are the ones on
either side of the operating point, but giving more will allow better
calculations. Both the DC and AC load lines may have grid tangents defined for
them, but it's usually unnecessary to provide both. If they are both provided,
the AC line's grid voltage tangents will be used in calculations.

Under the **Load Line** menu, there are selections (**Mark DC grid voltage
tangents** and **Mark AC grid voltage tangents**) to mark the DC or AC grid
voltage tangents. Choose the one you want. The view moves to where the first
tangent starts, and you may use the mouse or keyboard to place and rotate the
tangent. (When you start marking, adding or adjusting a tangent from the context
menu of the graph instead, you are zoomed in on that place.) Instructions will be available in the lower-right panel. At any point
you may zoom or pan as needed. Proceed until you have defined several or all of
the tangents in sequence. You will be prompted for the grid voltage of each
tangent (as labeled on the original paper graph). Each tangent must be accepted
before continuing to the next, then click **Done** (or choose **Done marking grid voltage tangents**) when completed
with all tangents. Tangents may be added, removed or edited individually afterwards.

If you are selecting tangents for a DC load line that had the cathode resistor
pre-defined, you will see hints that the operating point is within a range. The
operating point will be known once grid tangents are placed on either side of
it. Because those tangents define the operating point, they can't be changed
while an AC load line exists: remove the AC load line first.

## Visibility of graph elements

Graph elements such as load lines, labels, grid tangents and axes may be shown
or hidden via **Graph → Visibility** or by context menus for related graph elements.

## Data display

To the right of the graph is the data display area. This contains both user
entered and calculated data. Each row will have an information icon (ⓘ) which
may be hovered over or clicked for details on the source or calculation used.

## Graph files

Graph files are saved by default in the `data/graphs` directory. There is no autosave or undo at the moment, so it's best
to save your work as you go along. A graph file (and a template file) will refer
to the image file it uses, so that file must remain in place in order to use the
graph.

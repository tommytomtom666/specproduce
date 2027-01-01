# Examples

Each folder holds one finished design. Load the ones you want on the page *Examples* of the app, or with `python manage.py example 3_ventilation_unit`. That works without a language model and without an API key. Most take a few minutes, the ventilation unit and the temperature sensor for baby socks about a quarter of an hour, the octopus night light about an hour.

The same examples can be turned in 3D on the [website](https://tommytomtom666.github.io/specproduce/#samples).

<table>
<tr>
<td width="50%" valign="top">
<a href="1_mounting_bracket/README.md"><img src="../../docs/images/samples/mounting_bracket.jpg" alt="Three mounting brackets in different sizes"></a>

**[Mounting bracket](1_mounting_bracket/README.md)**<br>New dimensions without AI<br>0.229 kg, 1 piece

</td>
<td width="50%" valign="top">
<a href="6_linear_axis/README.md"><img src="../../docs/images/samples/linear_axis.jpg" alt="Two linear axes with different stepper motors"></a>

**[Linear axis](6_linear_axis/README.md)**<br>Swap purchased parts<br>3.49 kg, 22 pieces

</td>
</tr>
<tr>
<td width="50%" valign="top">
<a href="9_snowboard_binding/README.md"><img src="../../docs/images/samples/snowboard_binding.jpg" alt="Two snowboard bindings side by side, the right one with cut-outs in the foot holder"></a>

**[Snowboard binding](9_snowboard_binding/README.md)**<br>Change by specification<br>0.935 kg, 23 pieces

</td>
<td width="50%" valign="top">
<a href="7_rule_table/README.md"><img src="../../docs/images/samples/rule_table.jpg" alt="A short table in front of a long one with centre supports and a split top"></a>

**[Rope cross table with rulebook](7_rule_table/README.md)**<br>Rules that apply by themselves<br>24.7 kg, 15 pieces

</td>
</tr>
<tr>
<td width="50%" valign="top">
<a href="8_table_rebuild/README.md"><img src="../../docs/images/samples/table_rebuild.jpg" alt="Line drawing of the uploaded table next to a smaller rebuilt table"></a>

**[Table from STEP and DXF](8_table_rebuild/README.md)**<br>Finished models become parametric<br>24.7 kg, 15 pieces

</td>
<td width="50%" valign="top">
<a href="4_rope_cross_table/README.md"><img src="../../docs/images/samples/rope_cross_table.jpg" alt="Table with its panels laid out as in the cutting plan"></a>

**[Rope cross table](4_rope_cross_table/README.md)**<br>Cutting plan and drawings<br>24.7 kg, 15 pieces

</td>
</tr>
<tr>
<td width="50%" valign="top">
<a href="5_spirulina/README.md"><img src="../../docs/images/samples/spirulina.jpg" alt="Spirulina unit with open hood, paddle wheel and harvest tray"></a>

**[Spirulina unit](5_spirulina/README.md)**<br>Designed by the agents, moved in simulation<br>146.5 kg, 116 pieces

</td>
<td width="50%" valign="top">
<a href="3_ventilation_unit/README.md"><img src="../../docs/images/samples/ventilation_unit.jpg" alt="Ventilation unit with open doors, filter and fan"></a>

**[Ventilation unit](3_ventilation_unit/README.md)**<br>Large assemblies with collision check<br>301.8 kg, 310 pieces

</td>
</tr>
<tr>
<td width="50%" valign="top">
<a href="10_octopus_night_light/README.md"><img src="../../docs/images/samples/octopus_night_light.jpg" alt="Octopus night light, closed and glowing on the left, taken apart with camera and electronics on the right"></a>

**[Octopus night light](10_octopus_night_light/README.md)**<br>Mechanics, circuit and software in one design<br>0.847 kg, 106 pieces

</td>
<td width="50%" valign="top">
<a href="11_baby_sock_sensor/README.md"><img src="../../docs/images/samples/baby_sock_sensor.jpg" alt="Flat sensor pod next to its fabric pocket on the left, taken apart with battery, circuit board and temperature sensors on the right"></a>

**[Temperature sensor for baby socks](11_baby_sock_sensor/README.md)**<br>From one sentence to housing, circuit and phone page, by a real agent run<br>0.013 kg, 15 pieces

</td>
</tr>
<tr>
<td width="50%" valign="top">
<a href="12_base_frame/README.md"><img src="../../docs/images/samples/base_frame.jpg" alt="Ventilation unit floating above an orange base frame with four feet, thin lines show where the two projects join"></a>

**[Base frame for machines](12_base_frame/README.md)**<br>Plug projects together<br>35.4 kg, 18 pieces

</td>
<td width="50%" valign="top">
<a href="13_unit_roof/README.md"><img src="../../docs/images/samples/unit_roof.jpg" alt="Flat roof with a rain hood over its opening, floating above a ventilation unit"></a>

**[Weather roof for machines](13_unit_roof/README.md)**<br>A cut-out where the machine needs it<br>69.8 kg, 14 pieces

</td>
</tr>
</table>

## What is in a folder

| File | Content |
|---|---|
| `README.md` | Everything about the example on one page |
| `description.txt` | The task in the user's words |
| `spec.json` | Specification: requirements, components, parameters |
| `analysis.md` | Functions, variants, calculations |
| `model.py` | Parametric model in build123d |
| `output/` | Selected results: drawings, bill of materials, measurement, STEP file |
| `changes/` | Changes that were specified and accepted later |
| `rulebook.yaml` | Design rules |
| `circuit.json`, `software/` | Circuit and program, if the device has electronics |
| `blocks/` | Building blocks on top of the model |
| `parts/` | Purchased parts with data |
| `knowledge/` | Expert knowledge for the agents |

The spirulina unit and the temperature sensor for baby socks come from real agent runs. The octopus night light began with a real run and was finished by Claude. For the other examples Claude wrote analysis and code in advance. Building, measuring and simulation ran for real in all of them.

The README files and `output/` are generated, see [docs/examples](../../docs/examples).

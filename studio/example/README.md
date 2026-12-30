# Examples

Each folder holds one finished design. The app builds them on the first start, without a language model and without an API key. Only the octopus night light is left out there because it takes much longer. Build it with `python manage.py example 10_octopus_night_light`.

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
| `parts/` | Purchased parts with data |
| `knowledge/` | Expert knowledge for the agents |

The analysis and the code of the spirulina unit come from a real agent run. The octopus night light began with a real run and was finished by Claude. For the other examples Claude wrote analysis and code in advance. Building, measuring and simulation ran for real in all of them.

The README files and `output/` are generated, see [docs/examples](../../docs/examples).

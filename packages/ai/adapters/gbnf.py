"""GBNF Grammar generator from Pydantic schemas."""

from typing import Dict, Any
from pydantic import BaseModel


def generate_gbnf(model: type[BaseModel]) -> str:
    """Generate a deterministic GBNF grammar from a Pydantic BaseModel class."""
    defined_rules: Dict[str, str] = {}
    schema = model.model_json_schema()
    defs = schema.get("$defs", {})

    def _parse_schema(schema_dict: Dict[str, Any], rule_name: str) -> str:
        type_ = schema_dict.get("type", "object")

        if type_ == "object" and "properties" in schema_dict:
            properties = schema_dict["properties"]
            member_rules = []
            for key, prop_schema in properties.items():
                ref = prop_schema.get("$ref")
                if ref:
                    ref_name = ref.split("/")[-1]
                    ref_schema = defs.get(ref_name, {})
                    child_rule_name = f"obj_{ref_name.lower()}"
                    if child_rule_name not in defined_rules:
                        defined_rules[child_rule_name] = ""  # placeholder
                        defined_rules[child_rule_name] = _parse_schema(ref_schema, child_rule_name)
                    val_rule = child_rule_name
                else:
                    prop_type = prop_schema.get("type")
                    if prop_type == "string":
                        val_rule = "string"
                    elif prop_type in ("number", "integer"):
                        val_rule = "number"
                    elif prop_type == "boolean":
                        val_rule = "boolean"
                    elif prop_type == "array":
                        items = prop_schema.get("items", {})
                        items_ref = items.get("$ref")
                        if items_ref:
                            ref_name = items_ref.split("/")[-1]
                            ref_schema = defs.get(ref_name, {})
                            child_rule_name = f"obj_{ref_name.lower()}"
                            if child_rule_name not in defined_rules:
                                defined_rules[child_rule_name] = ""
                                defined_rules[child_rule_name] = _parse_schema(ref_schema, child_rule_name)
                            item_type_rule = child_rule_name
                        else:
                            item_prop_type = items.get("type", "string")
                            if item_prop_type == "string":
                                item_type_rule = "string"
                            elif item_prop_type in ("number", "integer"):
                                item_type_rule = "number"
                            elif item_prop_type == "boolean":
                                item_type_rule = "boolean"
                            else:
                                item_type_rule = "value"

                        array_rule_name = f"arr_{key.lower()}"
                        defined_rules[array_rule_name] = (
                            f'{array_rule_name} ::= "[" space ( {item_type_rule} '
                            f'( "," space {item_type_rule} )* )? space "]"'
                        )
                        val_rule = array_rule_name
                    else:
                        val_rule = "value"

                member_rules.append(f'space "\\"{key}\\"" space ":" space {val_rule}')

            members_str = ' "," '.join(member_rules)
            return f'{rule_name} ::= "{{" {members_str} "}}"'

        return f'{rule_name} ::= value'

    main_rule = _parse_schema(schema, "root")

    all_rules = [main_rule]
    for rule_body in defined_rules.values():
        if rule_body:
            all_rules.append(rule_body)

    all_rules.extend([
        'string ::= "\\"" [^\\"]* "\\""',
        'number ::= [0-9]+ ( "." [0-9]+ )?',
        'boolean ::= "true" | "false"',
        'value ::= string | number | boolean | "null"',
        'space ::= " "*',
    ])

    return "\n".join(all_rules)

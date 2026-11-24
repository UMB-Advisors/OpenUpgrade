# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _restaurant_table_layout(env):
    """20.0 keeps the geometry of a table in floor_plan_layout. The 20.0
    floor plan has rect/square/oval/circle shapes and reads html colors as
    they are"""
    openupgrade.add_columns(env, [("restaurant.table", "floor_plan_layout", "json")])
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE restaurant_table
        SET floor_plan_layout = jsonb_strip_nulls(jsonb_build_object(
            'left', position_h,
            'top', position_v,
            'width', width,
            'height', height,
            'shape', CASE
                WHEN shape = 'round' AND width = height THEN 'circle'
                WHEN shape = 'round' THEN 'oval'
                WHEN width = height THEN 'square'
                ELSE 'rect' END,
            'color', NULLIF(color, '')
        ))
        WHERE floor_plan_layout IS NULL
        """,
    )


def _restaurant_floor_layout(env):
    """The background color and image of a floor go to floor_plan_layout. The
    image is referenced by attachment id, and 20.0 only uses floor images
    that are attached to the floor but not to a field"""
    openupgrade.add_columns(env, [("restaurant.floor", "floor_plan_layout", "json")])
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE restaurant_floor floor
        SET floor_plan_layout = jsonb_strip_nulls(jsonb_build_object(
            'bgColor', NULLIF(floor.background_color, ''),
            'bgImage', CASE WHEN image.id IS NOT NULL
                THEN jsonb_build_object('id', image.id) END
        ))
        FROM restaurant_floor floor2
        LEFT JOIN LATERAL (
            SELECT id FROM ir_attachment
            WHERE res_model = 'restaurant.floor' AND res_id = floor2.id
                AND res_field IN ('floor_background_image', 'background_image')
            ORDER BY res_field = 'floor_background_image' DESC, id DESC
            LIMIT 1
        ) image ON TRUE
        WHERE floor2.id = floor.id AND floor.floor_plan_layout IS NULL
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE ir_attachment attachment SET res_field = NULL
        FROM restaurant_floor floor
        WHERE attachment.id = (floor.floor_plan_layout -> 'bgImage' ->> 'id')::int
            AND attachment.res_model = 'restaurant.floor'
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    _restaurant_table_layout(env)
    _restaurant_floor_layout(env)

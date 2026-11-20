"""Typed mechanical/kinematic values. Dimensions and modelling rules live in MT."""
ROBOT_SCHEMAS = {
    'RigidFrame': {'origin':'Point','axes':'List<List<Real>>'},
    'RotaryActuator': {
        'model':'String','housingForm':'String','bodyRadius':'Length','bodyHalfWidth':'Length',
        'bodyLength':'Length','mountRadius':'Length','mountHalfWidth':'Length','mountThickness':'Length',
        'mountBoltRadius':'Length','mountHoleRadius':'Length','mountBoltCount':'Integer','mountPhase':'Angle',
        'pilotRadius':'Length','outputRadius':'Length','outputBoltRadius':'Length','outputHoleRadius':'Length',
        'outputBoltCount':'Integer','outputPhase':'Angle','outputProjection':'Length','outputThickness':'Length',
        'boreRadius':'Length','cableReach':'Length','clearance':'Length',
    },
    'RobotJoint': {'name':'String','actuator':'Method<Length,RotaryActuator>',
                   'length':'Length','angle':'Angle','link':'Method<RobotLinkRequest,Solid>'},
    'RobotLinkRequest': {'start':'RigidFrame','fixed':'RigidFrame','end':'RigidFrame','actuator':'RotaryActuator',
                         'following':'List<RotaryActuator>','wall':'Length'},
    'URJointSettings': {'name':'String','angle':'Angle','lengthScale':'Real','offsetScale':'Real',
                        'actuator':'List<Method<Length,RotaryActuator>>','link':'Method<RobotLinkRequest,Solid>'},
    'URRobotSpec': {'name':'String','a':'List<Length>','d':'List<Length>','alpha':'List<Angle>',
                    'actuators':'List<Method<Length,RotaryActuator>>','baseRadius':'Length','reach':'Length',
                    'toolRadius':'Length','toolBore':'Length','toolBoltRadius':'Length','toolHoleRadius':'Length','toolHoleCount':'Integer'},
}

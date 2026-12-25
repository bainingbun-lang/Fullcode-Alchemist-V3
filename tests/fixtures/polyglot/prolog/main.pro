:- consult('sum.pro').

main :-
    sum(40, 2, Total),
    format("fca prolog ~w~n", [Total]).
